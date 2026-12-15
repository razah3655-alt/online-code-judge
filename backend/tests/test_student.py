from datetime import timedelta

import pytest

from app.models import Enrolment, Submission, User, now
from app.security import hash_password
from app.services.attempts import finish_due_attempts
from tests.conftest import login, make_user, run_jobs
from tests.factory import DOUBLE, make_problem, make_test


@pytest.fixture
def quiz(db, student):
    owner = make_user(db, "teacher")
    problem = make_problem(db, owner, starter_code={"python": "# start"})
    test = make_test(db, owner, [problem])
    return {"test": test, "problem": problem, "url": f"/api/student/tests/{test.id}",
            "work": f"/api/student/tests/{test.id}/problems/{problem.id}"}


@pytest.fixture
def started(student, quiz):
    assert student.post("/api/student/join", json={"access_code": "join-me"}).status_code == 200
    assert student.post(f"{quiz['url']}/start").status_code == 200
    return quiz


def code(text=DOUBLE["python"], language="python", **more):
    return {"language": language, "code": text, **more}


def test_join_with_code_and_password(db, student, quiz):
    assert student.get("/api/student/tests").json() == []
    assert student.post("/api/student/join", json={"access_code": "NOPE"}).status_code == 404
    quiz["test"].password_hash = hash_password("sesame")
    db.commit()
    assert student.post("/api/student/join", json={"access_code": "JOIN-ME"}).status_code == 404
    good = {"access_code": " join-me ", "password": "sesame"}
    assert student.post("/api/student/join", json=good).status_code == 200
    assert student.post("/api/student/join", json=good).status_code == 200  # joining twice is harmless
    assert len(student.get("/api/student/tests").json()) == 1


def test_access_codes_cannot_be_guessed_quickly(student, quiz):
    codes = [student.post("/api/student/join", json={"access_code": f"X{i}"}).status_code for i in range(25)]
    assert codes[-1] == 429


def test_problems_stay_hidden_until_the_timer_starts(student, quiz):
    student.post("/api/student/join", json={"access_code": "JOIN-ME"})
    assert "problems" not in student.get(quiz["url"]).json()
    assert student.put(f"{quiz['work']}/draft", json=code()).status_code == 409
    started = student.post(f"{quiz['url']}/start").json()
    assert started["running"] and started["ends_at"] > started["server_time"]
    problem = student.get(quiz["url"]).json()["problems"][0]
    assert problem["starter_code"]["python"] == "# start" and len(problem["examples"]) == 2
    assert student.post(f"{quiz['url']}/start").json()["ends_at"] == started["ends_at"]  # no second timer


@pytest.mark.parametrize("opens, closes", [(1, 2), (-2, -1)])
def test_cannot_start_outside_the_window(db, student, quiz, opens, closes):
    student.post("/api/student/join", json={"access_code": "JOIN-ME"})
    quiz["test"].opens_at, quiz["test"].closes_at = now() + timedelta(hours=opens), now() + timedelta(hours=closes)
    db.commit()
    assert student.post(f"{quiz['url']}/start").status_code == 409


def test_run_uses_public_cases_and_custom_input(db, student, started):
    sent = student.post(f"{started['work']}/run", json=code(custom_input="50"))
    assert sent.status_code == 202 and sent.json()["status"] == "queued"
    assert student.post(f"{started['work']}/run", json=code()).status_code == 409  # one at a time
    run_jobs("judge")
    result = student.get(f"/api/student/submissions/{sent.json()['id']}").json()
    assert (result["status"], result["verdict"], result["passed"], result["total"]) == ("finished", "Accepted", 2, 2)
    custom, first, _ = result["results"]
    assert (custom["number"], custom["stdout"], custom["verdict"]) == (0, "100\n", "Executed")
    assert (first["input"], first["expected_output"], first["stdout"]) == ("1\n", "2\n", "2\n")
    assert student.get("/api/student/submissions").json() == []  # a run is not a submission


def test_submit_counts_all_cases_and_sends_an_email(student, started, mail):
    sent = student.post(f"{started['work']}/submit", json=code()).json()
    assert student.post(f"{started['work']}/submit", json=code()).status_code == 409
    run_jobs()
    result = student.get(f"/api/student/submissions/{sent['id']}").json()
    assert (result["verdict"], result["passed"], result["total"]) == ("Accepted", 4, 4)
    assert "score" not in result and not result["released"]
    assert mail.messages[-1]["Subject"] == f"Submission #{sent['id']} received"
    assert student.get(started["url"]).json()["problems"][0]["progress"] == "solved"
    assert len(student.get("/api/student/submissions").json()) == 1


def test_submission_limit_and_run_limit(db, student, started):
    started["test"].max_submissions = 1
    db.commit()
    student.post(f"{started['work']}/submit", json=code("print(1)"))
    run_jobs("judge")
    assert "used all" in student.post(f"{started['work']}/submit", json=code()).json()["detail"]
    codes = []
    for _ in range(11):
        codes.append(student.post(f"{started['work']}/run", json=code("print(1)")).status_code)
        db.execute(Submission.__table__.update().values(status="finished"))
        db.commit()
    assert codes == [202] * 10 + [429]


def test_autosave_is_restored_per_language(student, started):
    student.put(f"{started['work']}/draft", json=code("py code"))
    student.put(f"{started['work']}/draft", json=code("cpp code", "cpp"))
    student.put(f"{started['work']}/draft", json=code("newer py code"))
    problem = student.get(started["url"]).json()["problems"][0]
    assert problem["drafts"] == {"python": "newer py code", "cpp": "cpp code"}
    assert problem["last_language"] == "python"


def test_time_up_blocks_work_and_submits_the_newest_draft(db, student, started, mail):
    student.put(f"{started['work']}/draft", json=code("old", "cpp"))
    student.put(f"{started['work']}/draft", json=code())
    enrolment = db.query(Enrolment).one()
    enrolment.ends_at = now() - timedelta(seconds=1)
    db.commit()
    for path, method in (("draft", student.put), ("run", student.post), ("submit", student.post)):
        assert method(f"{started['work']}/{path}", json=code()).status_code == 409
    finish_due_attempts(db)
    finish_due_attempts(db)  # a second round must not submit again
    run_jobs()
    sent = db.query(Submission).one()
    assert (sent.is_auto, sent.verdict, sent.language) == (True, "Accepted", "python")
    assert "Time is up" in mail.messages[-1].get_content()


def test_untouched_or_already_submitted_work_is_not_submitted_again(db, student, started):
    student.put(f"{started['work']}/draft", json=code("# start"))
    db.query(Enrolment).one().ends_at = now()
    db.commit()
    finish_due_attempts(db)
    assert db.query(Submission).count() == 0


def test_language_rules(db, student, started):
    started["test"].languages = ["python"]
    db.commit()
    assert student.post(f"{started['work']}/submit", json=code("int main(){}", "cpp")).status_code == 409
    assert student.post(f"{started['work']}/submit", json=code("x", "ruby")).status_code == 422
    assert student.post(f"{started['work']}/submit", json=code("  ")).status_code == 422


def test_results_only_after_release(db, student, started):
    sent = student.post(f"{started['work']}/submit", json=code()).json()
    run_jobs("judge")
    assert student.get(f"{started['url']}/results").status_code == 409
    submission = db.get(Submission, sent["id"])
    submission.override_score, submission.feedback = 8, "Nice"
    started["test"].results_released_at = now()
    db.commit()
    assert student.get(f"{started['url']}/results").json()["total"] == 8
    result = student.get(f"/api/student/submissions/{sent['id']}").json()
    assert (result["score"], result["feedback"]) == (8, "Nice")


def test_other_students_work_is_out_of_reach(db, student, started):
    sent = student.post(f"{started['work']}/submit", json=code("SECRET = 1")).json()
    make_user(db, "student", "other@example.com")
    other = login("other@example.com")
    for response in (other.get(f"/api/student/submissions/{sent['id']}"), other.get(started["url"]),
                     other.post(f"{started['work']}/submit", json=code()), other.get(f"{started['url']}/results")):
        assert response.status_code == 404 and "SECRET" not in response.text
    assert other.get("/api/student/submissions").json() == []
    assert db.query(User).count() == 3

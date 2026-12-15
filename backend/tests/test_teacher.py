import io
import json
import zipfile
from datetime import timedelta

import pytest

from app.models import AuditLog, Draft, Enrolment, Problem, Submission, User, now
from app.services.attempts import finish_due_attempts
from tests.conftest import login, make_user, run_jobs
from tests.factory import DOUBLE, enrol, make_problem, make_test, submit

CASES = [{"input": f"{n}\n", "expected_output": f"{2 * n}\n", "is_public": n <= 2} for n in range(1, 11)]


def new_problem(teacher, **values):
    body = {"title": "Double", "statement": "Double it", "reference_code": DOUBLE["python"], **values}
    response = teacher.post("/api/staff/problems", json=body)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def upload(teacher, problem_id, name, data):
    return teacher.post(f"/api/staff/problems/{problem_id}/cases/import", files={"file": (name, data)})


def test_body(problem_ids, **values):
    return {"title": "Quiz", "opens_at": (now() - timedelta(hours=1)).isoformat(),
            "closes_at": (now() + timedelta(hours=1)).isoformat(), "duration_minutes": 30,
            "languages": ["python"], "problem_ids": problem_ids, **values}


test_body.__test__ = False  # a helper, not a test


def test_publishing_needs_a_passing_reference_solution(teacher):
    problem_id = new_problem(teacher)
    url = f"/api/staff/problems/{problem_id}"
    assert teacher.post(f"{url}/publish").status_code == 409
    assert upload(teacher, problem_id, "cases.json", json.dumps(CASES)).status_code == 201
    assert "must pass every test case" in teacher.post(f"{url}/publish").json()["detail"]

    assert teacher.post(f"{url}/check").json()["reference_status"] == "running"
    run_jobs("judge")
    problem = teacher.get(url).json()
    assert problem["reference_status"] == "passed" and len(problem["reference_report"]["cases"]) == 10
    assert teacher.post(f"{url}/publish").json()["status"] == "published"

    # Changing a test case takes the problem back to draft until it is checked again.
    changed = teacher.put(f"{url}/cases/{problem['cases'][5]['id']}", json={**CASES[5], "expected_output": "999\n"}).json()
    assert (changed["status"], changed["reference_status"]) == ("draft", "none")
    teacher.post(f"{url}/check")
    run_jobs("judge")
    problem = teacher.get(url).json()
    assert problem["reference_status"] == "failed"
    assert problem["reference_report"]["cases"][5]["verdict"] == "Wrong Answer"
    assert teacher.post(f"{url}/publish").status_code == 409


def test_publishing_needs_enough_test_cases(teacher):
    problem_id = new_problem(teacher)
    upload(teacher, problem_id, "cases.json", json.dumps(CASES[:5]))
    teacher.post(f"/api/staff/problems/{problem_id}/check")
    run_jobs("judge")
    assert "at least 8 hidden" in teacher.post(f"/api/staff/problems/{problem_id}/publish").json()["detail"]


def test_change_during_the_check_is_not_marked_as_passed(teacher, monkeypatch):
    problem_id = new_problem(teacher)
    upload(teacher, problem_id, "cases.json", json.dumps(CASES))
    url = f"/api/staff/problems/{problem_id}"
    teacher.post(f"{url}/check")
    from app.services import reference
    original, done = reference.run_case, []

    def edit_meanwhile(*args):
        if not done:
            done.append(True)
            teacher.post(f"{url}/cases", json={"input": "1", "expected_output": "wrong"})
        return original(*args)

    monkeypatch.setattr(reference, "run_case", edit_meanwhile)
    run_jobs("judge")
    assert teacher.get(url).json()["reference_status"] == "none"


def test_reference_that_does_not_compile(teacher):
    problem_id = new_problem(teacher, reference_code="def (:")
    upload(teacher, problem_id, "cases.json", json.dumps(CASES))
    teacher.post(f"/api/staff/problems/{problem_id}/check")
    run_jobs("judge")
    report = teacher.get(f"/api/staff/problems/{problem_id}").json()
    assert report["reference_status"] == "failed" and "SyntaxError" in report["reference_report"]["compile_output"]


def test_cases_from_csv_and_zip(teacher):
    problem_id = new_problem(teacher)
    sheet = "input,expected_output,is_public,weight\n\"1\n2\",3,true,2\n4,8,false,1\n"
    cases = upload(teacher, problem_id, "cases.csv", sheet).json()["cases"]
    assert cases[0]["input"] == "1\n2" and cases[0]["weight"] == 2 and not cases[1]["is_public"]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, text in {"public1.in": "1", "public1.out": "2", "a.in": "3", "a.out": "6"}.items():
            archive.writestr(name, text)
    cases = upload(teacher, problem_id, "cases.zip", buffer.getvalue()).json()["cases"]
    assert [c["is_public"] for c in cases] == [True, False, False, True]


@pytest.mark.parametrize("name, data", [
    ("x.json", "not json"), ("x.json", "[]"), ("x.json", '[{"input": 5}]'), ("x.zip", "not a zip"), ("x.exe", "x"),
    ("x.csv", "a,b\n1,2\n"),
])
def test_broken_case_files_are_refused(teacher, name, data):
    assert upload(teacher, new_problem(teacher), name, data).status_code == 400


def test_limits_of_the_platform_apply(teacher):
    response = teacher.post("/api/staff/problems", json={"title": "Slow", "time_limit_ms": 99_000})
    assert response.status_code == 422


def test_create_test_and_assign_students(db, teacher, mail):
    owner = db.query(User).filter_by(role="teacher").one()
    problem = make_problem(db, owner)
    make_user(db, "student", "ali@example.com")
    created = teacher.post("/api/staff/tests", json=test_body([problem.id]))
    assert created.status_code == 201 and len(created.json()["access_code"]) == 8
    url = f"/api/staff/tests/{created.json()['id']}/students"
    emails = {"emails": ["ali@example.com", "nobody@example.com", "teacher@example.com"]}
    result = teacher.post(url, json=emails).json()
    assert result == {"added": 1, "unknown": ["nobody@example.com", "teacher@example.com"]}
    assert teacher.post(url, json=emails).json()["added"] == 0
    run_jobs("mail")
    assert [(m["To"], m["Subject"]) for m in mail.messages] == [("ali@example.com", "Test assigned: Quiz")]


def test_test_rules(db, teacher):
    owner = db.query(User).filter_by(role="teacher").one()
    draft, good = make_problem(db, owner, status="draft"), make_problem(db, owner)
    other = make_problem(db, make_user(db, "teacher", "other@example.com"))
    assert teacher.post("/api/staff/tests", json=test_body([draft.id])).status_code == 409
    assert teacher.post("/api/staff/tests", json=test_body([other.id])).status_code == 404
    assert teacher.post("/api/staff/tests", json=test_body([good.id, good.id])).status_code == 422
    backwards = test_body([good.id], closes_at=(now() - timedelta(days=1)).isoformat())
    assert teacher.post("/api/staff/tests", json=backwards).status_code == 422
    assert teacher.post("/api/staff/tests", json=test_body([good.id], access_code="SAME")).status_code == 201
    assert teacher.post("/api/staff/tests", json=test_body([good.id], access_code="same")).status_code == 409


@pytest.fixture
def judged(db, teacher):
    """A closed test with one wrong and one correct submission."""
    owner = db.query(User).filter_by(role="teacher").one()
    student = make_user(db, "student")
    problem = make_problem(db, owner)
    test = make_test(db, owner, [problem])
    enrolment = enrol(db, test, student)
    wrong = submit(db, enrolment, problem, "python", "print(2)")
    right = submit(db, enrolment, problem, "python", DOUBLE["python"])
    run_jobs("judge")
    return {"test": test, "problem": problem, "enrolment": enrolment, "wrong": wrong, "right": right}


def test_rejudge_after_fixing_a_case(db, teacher, judged):
    for case in judged["problem"].cases:
        case.expected_output = "2\n"
    db.commit()
    assert teacher.post(f"/api/staff/problems/{judged['problem'].id}/rejudge").json() == {"count": 2}
    assert teacher.post(f"/api/staff/submissions/{judged['wrong'].id}/rejudge").status_code == 409  # already waiting
    run_jobs("judge")
    assert teacher.get(f"/api/staff/submissions/{judged['wrong'].id}").json()["verdict"] == "Accepted"
    assert teacher.get(f"/api/staff/submissions/{judged['right'].id}").json()["verdict"] == "Wrong Answer"
    assert db.query(AuditLog).filter_by(action="rejudged problem").count() == 1


def test_override_survives_rejudge_and_can_be_removed(teacher, judged):
    url = f"/api/staff/submissions/{judged['wrong'].id}"
    assert teacher.put(f"{url}/review", json={"override_score": 11}).status_code == 422  # more than the marks
    assert teacher.put(f"{url}/review", json={"override_score": 7.5, "feedback": "Good try"}).json()["score"] == 7.5
    teacher.post(f"{url}/rejudge")
    run_jobs("judge")
    data = teacher.get(url).json()
    assert (data["score"], data["automatic_score"], data["feedback"]) == (7.5, 0, "Good try")
    assert teacher.put(f"{url}/review", json={"override_score": None}).json()["score"] == 0
    assert any(r["action"] == "overrode mark" for r in admin_audit())


def admin_audit():
    from app.db import SessionLocal
    with SessionLocal() as db:
        return [{"action": r.action} for r in db.query(AuditLog)]


def test_release_only_after_closing_and_judging(db, teacher, judged, mail):
    url = f"/api/staff/tests/{judged['test'].id}"
    assert "Close the test" in teacher.post(f"{url}/release").json()["detail"]
    assert teacher.post(f"{url}/close").json()["status"] == "closed"
    assert "still being judged" in teacher.post(f"{url}/release").json()["detail"]
    finish_due_attempts(db)
    released = teacher.post(f"{url}/release")
    assert released.json()["results_released_at"]
    assert teacher.post(f"{url}/release").status_code == 409
    run_jobs("mail")
    assert [(m["To"], m["Subject"]) for m in mail.messages] == [("student@example.com", "Results released: Quiz")]


def test_results_and_csv(db, teacher, judged):
    db.get(User, judged["enrolment"].student_id).name = "=HYPERLINK(1)"
    db.commit()
    url = f"/api/staff/tests/{judged['test'].id}/results"
    row = teacher.get(url).json()[0]
    assert row["total"] == 10 and row["problems"][0]["submission_id"] == judged["right"].id
    sheet = teacher.get(f"{url}.csv").text.splitlines()
    assert sheet[0] == "name,email,Double it,total" and sheet[1].startswith("'=HYPERLINK(1),")


def test_judge_sees_drafts_and_hidden_details(db, teacher, judged):
    db.add(Draft(enrolment_id=judged["enrolment"].id, problem_id=judged["problem"].id, language="cpp", code="int x;"))
    db.commit()
    url = f"/api/staff/tests/{judged['test'].id}/drafts/{judged['enrolment'].id}"
    assert teacher.get(url).json()[0]["code"] == "int x;"
    results = teacher.get(f"/api/staff/submissions/{judged['wrong'].id}").json()["results"]
    assert results[2]["hidden"] and results[2]["expected_output"] == "42\n"


def test_other_judge_gets_nothing_and_admin_only_reads(db, judged):
    make_user(db, "teacher", "other@example.com")
    make_user(db, "admin")
    other, admin = login("other@example.com"), login("admin@example.com", admin=True)
    paths = [f"problems/{judged['problem'].id}", f"tests/{judged['test'].id}", f"tests/{judged['test'].id}/results",
             f"tests/{judged['test'].id}/results.csv", f"submissions/{judged['right'].id}",
             f"tests/{judged['test'].id}/drafts/{judged['enrolment'].id}"]
    for path in paths:
        assert other.get(f"/api/staff/{path}").status_code == 404, path
        assert admin.get(f"/api/staff/{path}").status_code == 200, path
    for path in ("problems", "tests"):
        assert other.get(f"/api/staff/{path}").json() == []
    assert other.get("/api/staff/submissions").json()["total"] == 0
    assert other.post(f"/api/staff/submissions/{judged['right'].id}/rejudge").status_code == 404
    assert other.post(f"/api/staff/tests/{judged['test'].id}/release").status_code == 404
    assert admin.post(f"/api/staff/submissions/{judged['right'].id}/rejudge").status_code == 403


def test_problem_in_use_is_archived_not_deleted(db, teacher, judged):
    url = f"/api/staff/problems/{judged['problem'].id}"
    assert teacher.delete(url).status_code == 409
    assert teacher.post(f"{url}/archive").json()["status"] == "archived"
    assert db.query(Submission).count() == 2 and db.query(Problem).count() == 1 and db.query(Enrolment).count() == 1

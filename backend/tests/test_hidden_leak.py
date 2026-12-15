"""The hidden test case leak test.

Hidden inputs and outputs contain words that appear nowhere else. A student then tries everything: every endpoint and
page, failed and hostile submissions, error responses, emails and logs. The words must never come back.
"""
import logging

import pytest
from fastapi.routing import APIRoute

from app.access import PUBLIC
from app.logs import JsonFormatter
from app.main import app
from app.models import CaseResult, Submission, now
from tests.conftest import login, make_user, run_jobs
from tests.factory import make_problem, make_test

SECRET_IN, SECRET_OUT = "hiddeninputcanary7731", "hiddenoutputcanary9942"
CASES = [(True, "open question\n", "open answer\n"), (True, "second\n", "second answer\n"),
         (False, f"{SECRET_IN}\n", f"{SECRET_OUT}\n"), (False, f"{SECRET_IN} again\n", f"{SECRET_OUT} again\n")]

ATTEMPTS = {
    "prints its input": ("python", "print(input())"),
    "prints input to stderr and crashes": ("python", "import sys\nsys.stderr.write(sys.stdin.read())\nraise SystemExit(3)"),
    "input inside an exception": ("python", "raise ValueError(input())"),
    "input in an endless output": ("python", "t = input()\nwhile True: print(t)"),
    "input, then a timeout": ("python", "print(input(), flush=True)\nwhile True: pass"),
    "tries to save the input": ("python", "open('/tmp/x','w').write(input()); print(open('/tmp/x').read())"),
    "looks for files": ("python", "import os\nfor d, _, f in os.walk('/work'):\n    for n in f: print(open(d+'/'+n,'rb').read())"),
    "compile error": ("cpp", "#include \"/work/expected.txt\"\nint main(){}"),
    "java exception": ("java", "public class Main{public static void main(String[] a){throw new RuntimeException("
                               "new java.util.Scanner(System.in).nextLine());}}"),
}


class Collector(logging.Handler):
    def __init__(self):
        super().__init__()
        self.lines = []
        self.setFormatter(JsonFormatter())

    def emit(self, record):
        self.lines.append(self.format(record))


@pytest.fixture
def logs():
    collector = Collector()
    logging.getLogger().addHandler(collector)
    yield collector.lines
    logging.getLogger().removeHandler(collector)


def clean(text: str, where: str) -> None:
    for secret in (SECRET_IN, SECRET_OUT, SECRET_IN[:12], SECRET_OUT[:12]):
        assert secret not in text, f"hidden test data leaked through {where}"


@pytest.mark.parametrize("released", [False, True])
def test_hidden_cases_never_reach_a_student(db, student, mail, logs, released):
    owner = make_user(db, "teacher")
    problem = make_problem(db, owner, cases=CASES, reference_code=f"print('{SECRET_OUT}')", ai_weight=20,
                           marking_notes=f"accepts {SECRET_OUT}", time_limit_ms=1000)
    test = make_test(db, owner, [problem], max_submissions=100)
    base, work = f"/api/student/tests/{test.id}", f"/api/student/tests/{test.id}/problems/{problem.id}"
    student.post("/api/student/join", json={"access_code": "JOIN-ME"})
    student.post(f"{base}/start")

    for name, (language, code) in ATTEMPTS.items():
        for action in ("submit", "run"):
            db.execute(Submission.__table__.update().where(Submission.kind == "run").values(status="finished"))
            db.commit()
            sent = student.post(f"{work}/{action}", json={"language": language, "code": code})
            assert sent.status_code == 202, sent.text
            clean(sent.text, f"{action}: {name}")
            run_jobs()
            clean(student.get(f"/api/student/submissions/{sent.json()['id']}").text, f"{action} result: {name}")

    # The attack really happened: the staff view does contain what the programs read.
    stored = " ".join(r.stdout + r.stderr for r in db.query(CaseResult))
    assert SECRET_IN in stored

    if released:
        test.results_released_at = now()
        db.commit()

    ids = [row["id"] for row in student.get("/api/student/submissions").json()]
    assert len(ids) == len(ATTEMPTS)
    for submission_id in ids:
        body = student.get(f"/api/student/submissions/{submission_id}").json()
        for result in body["results"]:
            if result["hidden"]:
                assert set(result) == {"number", "hidden", "verdict"}

    # Every address of the application, with real and with nonsense ids, with and without a body.
    values = {"user_id": 1, "problem_id": problem.id, "case_id": problem.cases[2].id, "proposal_id": 1,
              "test_id": test.id, "enrolment_id": 1, "submission_id": ids[0], "path": "student"}
    called = 0
    for route in app.routes:
        if not isinstance(route, APIRoute) or route.path == "/api/auth/logout":
            continue
        for method in route.methods:
            for replacement in (values, {key: 999_999 for key in values}, {key: "x'\"<" for key in values}):
                path = route.path.replace("{path:path}", "{path}").format(**replacement)
                for body in (None, {"language": "python", "code": "print(input())"}, {"wrong": [1]}):
                    response = student.request(method, path, json=body)
                    clean(response.text + str(response.headers), f"{method} {path}")
                    called += 1
                    if route.path not in PUBLIC and "/api/student/" not in route.path:
                        assert response.status_code == 403
    assert called > 500

    run_jobs()
    assert mail.messages
    clean(" ".join(str(m) for m in mail.messages), "an email")
    assert logs
    clean(" ".join(logs), "a log")


def test_error_page_and_log_do_not_repeat_the_data(db, student, monkeypatch, logs):
    from app.routers import student as routes

    def explode(*args, **kwargs):
        raise RuntimeError(f"unexpected value {SECRET_IN}")

    monkeypatch.setattr(routes.student_view, "submission", explode)
    owner = make_user(db, "teacher")
    problem = make_problem(db, owner, cases=CASES)
    test = make_test(db, owner, [problem])
    student.post("/api/student/join", json={"access_code": "JOIN-ME"})
    student.post(f"/api/student/tests/{test.id}/start")
    response = student.post(f"/api/student/tests/{test.id}/problems/{problem.id}/submit",
                            json={"language": "python", "code": "x"})
    assert response.status_code == 500 and "RuntimeError at" in " ".join(logs)
    clean(response.text, "an error response")
    clean(" ".join(logs), "the error log")


def test_case_turned_hidden_later_disappears(db, student):
    owner = make_user(db, "teacher")
    problem = make_problem(db, owner, cases=CASES)
    make_test(db, owner, [problem])
    student.post("/api/student/join", json={"access_code": "JOIN-ME"})
    student.post("/api/student/tests/1/start")
    sent = student.post("/api/student/tests/1/problems/1/submit", json={"language": "python", "code": "print(input())"})
    run_jobs("judge")
    url = f"/api/student/submissions/{sent.json()['id']}"
    assert "open question" in student.get(url).text
    problem.cases[0].is_public = False
    db.commit()
    assert "open question" not in student.get(url).text.replace("\\n", "")
    assert login("student@example.com").get(url).json()["results"][0] == {
        "number": 1, "hidden": True, "verdict": "Wrong Answer"}

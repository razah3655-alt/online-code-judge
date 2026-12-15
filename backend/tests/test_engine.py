"""Real programs through the real queue handler, runner and sandbox containers."""
import pytest

from app.models import Job
from app.services import runner_client
from tests.conftest import make_user, run_jobs
from tests.factory import DOUBLE, enrol, make_problem, make_test, submit

PROGRAMS = {
    "Accepted": DOUBLE,
    "Wrong Answer": {
        "python": "print(int(input()) * 3)",
        "cpp": "#include <iostream>\nint main(){std::cout<<7;}",
        "java": "public class Main{public static void main(String[] a){System.out.println(7);}}",
    },
    "Compilation Error": {
        "python": "def broken(:\n  pass",
        "cpp": "int main(){ return missing; }",
        "java": "public class Main{ void x(){ int a = \"text\"; } }",
    },
    "Runtime Error": {
        "python": "print(1 // 0)",
        "cpp": "#include <cstdlib>\nint main(){ std::abort(); }",
        "java": "public class Main{public static void main(String[] a){int[] x=new int[1]; x[5]=1;}}",
    },
    "Time Limit Exceeded": {
        "python": "while True: pass",
        "cpp": "int main(){ volatile long i=0; while(true) i=i+1; }",
        "java": "public class Main{public static void main(String[] a){long i=0; while(true) i++;}}",
    },
    "Memory Limit Exceeded": {
        "python": "x = []\nwhile True: x.append(bytearray(5_000_000))",
        "cpp": "#include <vector>\nint main(){std::vector<char*> v; while(true){char*p=new char[5000000]; "
               "for(int i=0;i<5000000;i+=4096)p[i]=1; v.push_back(p);}}",
        "java": "import java.util.*;\npublic class Main{public static void main(String[] a){List<byte[]> x="
                "new ArrayList<>(); while(true) x.add(new byte[5000000]);}}",
    },
    "Output Limit Exceeded": {
        "python": "while True: print('x' * 1000)",
        "cpp": "#include <cstdio>\nint main(){ while(true) puts(\"xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\"); }",
        "java": "public class Main{public static void main(String[] a){String s=\"x\".repeat(1000); "
                "while(true) System.out.println(s);}}",
    },
}


def judge(db, language, code, **problem_values):
    teacher, student = make_user(db, "teacher"), make_user(db, "student")
    problem = make_problem(db, teacher, **{"time_limit_ms": 2000, "memory_limit_mb": 64, **problem_values})
    submission = submit(db, enrol(db, make_test(db, teacher, [problem]), student), problem, language, code)
    run_jobs("judge")
    db.refresh(submission)
    return submission


@pytest.mark.parametrize("language", ["python", "cpp", "java"])
@pytest.mark.parametrize("verdict", PROGRAMS)
def test_every_verdict_in_every_language(db, language, verdict):
    submission = judge(db, language, PROGRAMS[verdict][language], stop_on_first_failure=True)
    assert (submission.verdict, submission.status) == (verdict, "finished")
    if verdict == "Accepted":
        assert (submission.passed, submission.total, submission.score) == (4, 4, 10)
        assert submission.time_ms > 0 and submission.memory_kb > 500
    if verdict == "Compilation Error":
        assert submission.compile_output and submission.results == []


def test_internal_error_is_retried_and_never_blames_the_student(db, monkeypatch):
    calls = []

    def broken(path, body):
        calls.append(path)
        raise ConnectionError("runner is down")

    monkeypatch.setattr(runner_client, "_post", broken)
    submission = judge(db, "python", DOUBLE["python"])
    assert len(calls) == 3
    assert (submission.verdict, submission.score) == ("Internal Error", None)
    assert db.query(Job).filter_by(kind="judge_submission").one().status == "failed"


def test_partial_score_and_run_all_cases(db):
    submission = judge(db, "python", "n = int(input())\nprint(n * 2 if n > 0 else 0)")
    assert [r.verdict for r in submission.results] == ["Accepted"] * 3 + ["Wrong Answer"]
    assert (submission.passed, submission.total, submission.score) == (3, 4, 5)  # 1 of 2 hidden cases


def test_stop_on_first_failure(db):
    submission = judge(db, "python", "print(0)", stop_on_first_failure=True)
    assert len(submission.results) == 1 and submission.total == 4


def test_large_input_and_unread_input(db):
    big = " ".join(["7"] * 300_000)
    cases = [(True, big, "300000"), (False, big, "300000")]
    assert judge(db, "python", "print(len(input().split()))", cases=cases).verdict == "Accepted"


def test_program_may_ignore_its_input(db):
    cases = [(True, "x" * 1_000_000, "hi")]
    assert judge(db, "python", "print('hi')", cases=cases).verdict == "Accepted"


def test_job_delivered_twice_is_judged_once(db):
    submission = judge(db, "python", DOUBLE["python"])
    from app import worker
    finished = submission.finished_at
    worker.run_job(db.query(Job).filter_by(kind="judge_submission").one().id)
    db.refresh(submission)
    assert submission.finished_at == finished and len(submission.results) == 4

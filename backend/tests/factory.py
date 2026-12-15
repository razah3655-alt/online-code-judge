"""Creates test data directly in the database."""
from datetime import timedelta

from app.models import Enrolment, Problem, Submission, Test, TestCase, TestProblem, User, now
from app.services import queue

DOUBLE = {  # correct solutions of "read a number, print it doubled"
    "python": "print(int(input()) * 2)",
    "cpp": "#include <iostream>\nint main(){long long n; std::cin>>n; std::cout<<n*2<<std::endl;}",
    "java": "import java.util.*;\npublic class Main{public static void main(String[] a){"
            "System.out.println(new Scanner(System.in).nextLong()*2);}}",
}


def make_problem(db, owner: User, cases=None, **values) -> Problem:
    """cases: list of (is_public, input, expected output). The default problem doubles a number."""
    cases = cases or [(True, "1\n", "2\n"), (True, "5\n", "10\n"), (False, "21\n", "42\n"), (False, "-3\n", "-6\n")]
    problem = Problem(owner_id=owner.id, title="Double it", statement="Print the number doubled.",
                      status="published", reference_status="passed", reference_code=DOUBLE["python"],
                      ai_weight=0, starter_code={})
    for key, value in values.items():
        setattr(problem, key, value)
    problem.cases = [TestCase(position=i, is_public=p, input=given, expected_output=expected)
                     for i, (p, given, expected) in enumerate(cases, start=1)]
    db.add(problem)
    db.commit()
    return problem


def make_test(db, owner: User, problems: list[Problem], **values) -> Test:
    test = Test(owner_id=owner.id, title="Quiz", opens_at=now() - timedelta(hours=1),
                closes_at=now() + timedelta(hours=1), duration_minutes=30, access_code="JOIN-ME",
                languages=["python", "cpp", "java"])
    for key, value in values.items():
        setattr(test, key, value)
    test.problems = [TestProblem(problem_id=p.id, position=i) for i, p in enumerate(problems, start=1)]
    db.add(test)
    db.commit()
    return test


def enrol(db, test: Test, student: User, started: bool = True) -> Enrolment:
    enrolment = Enrolment(test_id=test.id, student_id=student.id)
    if started:
        enrolment.started_at, enrolment.ends_at = now(), now() + timedelta(minutes=30)
    db.add(enrolment)
    db.commit()
    return enrolment


def submit(db, enrolment: Enrolment, problem: Problem, language: str, code: str, kind="submit", **values) -> Submission:
    submission = Submission(enrolment_id=enrolment.id, problem_id=problem.id, kind=kind,
                            language=language, code=code, **values)
    db.add(submission)
    db.flush()
    queue.enqueue(db, "judge", "judge_submission", submission.id)
    db.commit()
    return submission

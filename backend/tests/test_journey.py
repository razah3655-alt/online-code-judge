"""The complete journey in a real browser: admin, judge and student, with the real worker, sandbox and mail catcher.

The test starts its own web server and worker on the test database, so the demo data is never touched.
"""
import json
import os
import re
import subprocess
import sys
import time
import uuid

import httpx
import pytest
from playwright.sync_api import Page, expect, sync_playwright

from tests.conftest import PASSWORD, make_user

SITE = "http://localhost:8001"
MAILPIT = "http://mailpit:8025"
SECRET = "737373"  # input of a hidden test case; its output is 1474746
NEW_PASSWORD = "Journey-pass-2026"
HIDDEN = [{"input": f"{n}\n", "expected_output": f"{2 * int(n)}\n"} for n in ("0", "-1", "7", "100", "-50", "999", "12345", SECRET)]


def wait_until(check, seconds: int = 60):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if result := check():
            return result
        time.sleep(0.5)
    raise AssertionError("waited too long")


@pytest.fixture
def site(clean):
    """clean comes first, so that nothing runs while the tables are emptied."""
    env = {**os.environ, "APP_BASE_URL": SITE}
    programs = [
        subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8001", "--no-access-log"], env=env),
        subprocess.Popen([sys.executable, "-m", "app.worker"], env=env),
    ]

    def healthy() -> bool:
        try:
            return httpx.get(f"{SITE}/health", trust_env=False).status_code == 200
        except httpx.HTTPError:
            return False

    try:
        wait_until(healthy)
        yield SITE
    finally:
        for program in programs:
            program.terminate()
        for program in programs:
            program.wait(30)


@pytest.fixture
def new_page(site):
    """Every person gets their own browser window with their own cookies."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()

        def create() -> Page:
            page = browser.new_context(base_url=site, viewport={"width": 1366, "height": 768}).new_page()
            page.on("dialog", lambda dialog: dialog.accept())
            page.on("pageerror", lambda error: errors.append(str(error)))
            return page

        errors: list[str] = []
        yield create
        browser.close()
        assert errors == []


def email(to: str, subject: str) -> str:
    """The text of an email in the mail catcher."""
    def find():
        found = httpx.get(f"{MAILPIT}/api/v1/search", params={"query": f'to:{to} subject:"{subject}"'}, trust_env=False)
        return found.json()["messages"]

    message = wait_until(find)[0]
    return httpx.get(f"{MAILPIT}/api/v1/message/{message['ID']}", trust_env=False).json()["Text"]


def log_in(page: Page, address: str, password: str, path: str = "/login") -> None:
    page.goto(path)
    page.get_by_label("Email").fill(address)
    page.get_by_label("Password").fill(password)
    page.get_by_role("button", name="Log in").click()


def accept_invitation(page: Page, address: str) -> None:
    page.goto(re.search(r"http\S+set-password\S+", email(address, "You are invited"))[0])
    page.get_by_label("New password").fill(NEW_PASSWORD)
    page.get_by_role("button", name="Save password").click()
    expect(page.get_by_role("status")).to_be_visible()
    log_in(page, address, NEW_PASSWORD)


def write_code(page: Page, editor: str, code: str) -> None:
    page.get_by_role("textbox", name=editor).focus()
    page.keyboard.press("Control+A")
    page.keyboard.insert_text(code)


def create_problem(judge: Page) -> None:
    judge.get_by_role("link", name="New problem").click()
    judge.get_by_label("Title").fill("Double it")
    judge.get_by_label("Statement").fill("Read a number and print it **doubled**.")
    write_code(judge, "Reference solution", "print(int(input()) * 2)")
    judge.get_by_role("button", name="Create problem").click()

    judge.get_by_role("button", name="Add test case").click()
    for number in (2, 5):
        judge.get_by_label("Visibility").select_option("public")
        judge.get_by_label("Test input").fill(f"{number}\n")
        judge.get_by_label("Expected output").fill(f"{number * 2}\n")
        judge.get_by_role("button", name="Save test case").click()
        expect(judge.get_by_label("Test input")).to_have_value("")
    judge.get_by_role("button", name="Close", exact=True).click()
    judge.get_by_label("Import JSON").set_input_files(
        {"name": "hidden.json", "mimeType": "application/json", "buffer": json.dumps(HIDDEN).encode()})
    expect(judge.get_by_text("draft 2 public and 8 hidden test cases", exact=True)).to_be_visible()
    expect(judge.get_by_role("button", name="Publish")).to_be_disabled()  # not checked yet

    # The AI proposes inputs, the reference solution adds the outputs, the judge approves one.
    judge.get_by_role("button", name="Propose test cases").click()
    judge.get_by_role("button", name="Add as hidden").first.click(timeout=60_000)
    expect(judge.get_by_text("draft 2 public and 9 hidden test cases", exact=True)).to_be_visible()

    judge.get_by_role("button", name="Run reference check").click()
    expect(judge.get_by_text("passed all 11 test cases")).to_be_visible(timeout=90_000)
    judge.get_by_role("button", name="Publish").click()
    expect(judge.get_by_text("The problem is published.")).to_be_visible()


def create_test(judge: Page) -> str:
    judge.get_by_role("link", name="Tests", exact=True).click()
    judge.get_by_role("link", name="New test").click()
    judge.get_by_label("Title").fill("Journey quiz")
    judge.get_by_label("Double it (10 marks)").check()
    judge.get_by_role("button", name="Create test").click()
    expect(judge.get_by_role("heading", name="Journey quiz")).to_be_visible()
    return judge.locator(".tile", has_text="Access code").locator("strong").inner_text()


def solve(student: Page, access_code: str) -> None:
    student.get_by_label("Access code").fill(access_code)
    student.get_by_role("button", name="Join test").click()
    student.get_by_role("button", name="Start").click()
    expect(student.get_by_role("timer")).to_contain_text("00:59:")

    # Autosave: the code is still there after a reload.
    write_code(student, "Code editor", "print(4)  # only the first example")
    expect(student.get_by_text("Saved at")).to_be_visible()
    student.reload()
    expect(student.locator(".view-lines")).to_contain_text("only the first example")

    student.get_by_role("button", name="Run", exact=True).click()
    expect(student.get_by_text("1 of 2 test cases passed")).to_be_visible(timeout=60_000)
    student.get_by_role("button", name="Submit", exact=True).click()
    expect(student.get_by_text("1 of 11 test cases passed")).to_be_visible(timeout=60_000)
    expect(student.locator(".case", has_text="hidden")).to_have_count(9)
    assert SECRET not in student.content() and "1474746" not in student.content()

    write_code(student, "Code editor", "print(int(input()) * 2)")
    student.get_by_role("button", name="Submit", exact=True).click()
    expect(student.get_by_text("11 of 11 test cases passed")).to_be_visible(timeout=60_000)
    expect(student.get_by_role("button", name="Double it")).to_contain_text("solved")


def review_and_release(judge: Page) -> None:
    judge.get_by_role("link", name="Submissions", exact=True).first.click()
    expect(judge.get_by_role("row").filter(has_text="Wrong Answer")).to_contain_text("1 of 11")
    judge.get_by_role("row").filter(has_text="Accepted").get_by_role("link").click()
    expect(judge.get_by_text("Likely correct")).to_be_visible(timeout=60_000)
    expect(judge.get_by_text("Rule-based mock, not AI")).to_be_visible()  # the demo has no real model
    judge.get_by_label("Feedback for the student").fill("Well done.")
    judge.get_by_role("button", name="Save review").click()
    expect(judge.get_by_text("Review saved.")).to_be_visible()

    judge.get_by_role("link", name="Tests", exact=True).click()
    judge.get_by_role("link", name="Journey quiz").click()
    judge.get_by_role("button", name="Close test now").click()
    released = judge.get_by_text("Results released at")

    def release() -> bool:  # refused for a moment, until the worker has finished the attempt of the student
        if not released.is_visible():
            judge.get_by_role("button", name="Release results").click()
            judge.wait_for_timeout(1000)
        return released.is_visible()

    wait_until(release)


def test_complete_journey(db, new_page):
    run = uuid.uuid4().hex[:8]  # the mail catcher also has the emails of earlier runs
    judge_email, student_email = f"judge-{run}@example.com", f"student-{run}@example.com"
    make_user(db, "admin", email="admin@example.com")

    admin = new_page()
    log_in(admin, "admin@example.com", PASSWORD, "/admin/login")
    expect(admin.get_by_role("heading", name="System health")).to_be_visible()
    admin.get_by_role("link", name="Accounts").click()
    for name, address, role in (("Jo Judge", judge_email, "teacher"), ("Sam Student", student_email, "student")):
        admin.get_by_label("Name", exact=True).fill(name)
        admin.get_by_label("Email", exact=True).fill(address)
        admin.get_by_label("Role", exact=True).select_option(role)
        admin.get_by_role("button", name="Create and invite").click()
        expect(admin.get_by_role("cell", name=address)).to_be_visible()

    judge = new_page()
    accept_invitation(judge, judge_email)
    create_problem(judge)
    access_code = create_test(judge)

    student = new_page()
    accept_invitation(student, student_email)
    solve(student, access_code)
    student.goto("/staff/submissions")  # a student is sent back to their own pages
    expect(student.get_by_role("heading", name="My tests")).to_be_visible()

    review_and_release(judge)
    email(student_email, "Results released")
    student.goto("/student")
    student.get_by_role("link", name="Results").click()
    expect(student.get_by_text("of 10 marks")).to_be_visible()
    student.get_by_role("link", name="Details and feedback").click()
    expect(student.get_by_text("Well done.")).to_be_visible()
    assert SECRET not in student.content()


def test_running_stack_is_healthy():
    """The web service that docker compose started, as a visitor sees it."""
    report = httpx.get("http://web:8000/health", trust_env=False)
    assert report.status_code == 200
    assert report.json() == {"status": "ok", "database": "ok", "queue": "ok", "worker": "ok", "runner": "ok"}

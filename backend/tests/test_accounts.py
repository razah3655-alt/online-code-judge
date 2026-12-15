import re

from sqlalchemy import select

from app.models import AuditLog, EmailLog, LoginSession, User
from tests.conftest import PASSWORD, login, make_user, new_client, run_jobs


def token_from(mail) -> str:
    return re.search(r"#token=(\S+)", mail.messages[-1].get_content()).group(1)


def test_passwords_are_hashed_with_argon2(db, anonymous):
    anonymous.post("/api/auth/register", json={"name": "Ali", "email": "ali@example.com", "password": PASSWORD})
    user = db.scalar(select(User))
    assert user.password_hash.startswith("$argon2id$") and PASSWORD not in user.password_hash


def test_register_verify_login(anonymous, mail):
    body = {"name": "Ali", "email": "Ali@Example.com", "password": PASSWORD}
    assert anonymous.post("/api/auth/register", json=body).status_code == 202
    run_jobs("mail")
    assert mail.messages[-1]["To"] == "ali@example.com"
    assert mail.messages[-1]["Subject"] == "Verify your email address"

    credentials = {"email": "ali@example.com", "password": PASSWORD}
    assert anonymous.post("/api/auth/login", json=credentials).status_code == 403  # not verified yet
    token = token_from(mail)
    assert anonymous.post("/api/auth/verify-email", json={"token": token}).status_code == 200
    assert anonymous.post("/api/auth/verify-email", json={"token": token}).status_code == 400  # works once
    assert anonymous.post("/api/auth/login", json=credentials).json()["role"] == "student"
    run_jobs("mail")
    assert mail.messages[-1]["Subject"] == "Welcome to the Online Judge"


def test_register_does_not_reveal_existing_accounts(db, anonymous):
    make_user(db, "student", "ali@example.com")
    body = {"name": "Other", "email": "ali@example.com", "password": PASSWORD}
    known = anonymous.post("/api/auth/register", json=body)
    unknown = anonymous.post("/api/auth/register", json={**body, "email": "new@example.com"})
    assert known.status_code == unknown.status_code and known.json() == unknown.json()


def test_password_reset_ends_old_sessions(db, anonymous, mail):
    make_user(db, "student", "ali@example.com")
    old = login("ali@example.com")
    anonymous.post("/api/auth/forgot-password", json={"email": "ali@example.com"})
    run_jobs("mail")
    assert mail.messages[-1]["Subject"] == "Reset your password"
    reset = {"token": token_from(mail), "password": "Brand-new-pass-77"}
    assert anonymous.post("/api/auth/set-password", json=reset).status_code == 200
    assert anonymous.post("/api/auth/set-password", json=reset).status_code == 400
    assert old.get("/api/auth/me").json()["user"] is None
    assert anonymous.post("/api/auth/login", json={"email": "ali@example.com", "password": PASSWORD}).status_code == 401
    good = {"email": "ali@example.com", "password": "Brand-new-pass-77"}
    assert anonymous.post("/api/auth/login", json=good).status_code == 200


def test_unknown_address_gets_the_same_reset_answer(db, anonymous, mail):
    make_user(db, "student", "ali@example.com")
    known = anonymous.post("/api/auth/forgot-password", json={"email": "ali@example.com"})
    unknown = anonymous.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
    assert known.json() == unknown.json()
    run_jobs("mail")
    assert len(mail.messages) == 1


def test_weak_password_is_refused_and_not_repeated(anonymous):
    response = anonymous.post("/api/auth/register", json={"name": "A", "email": "a@example.com", "password": "short1"})
    assert response.status_code == 422 and "short1" not in response.text


def test_admin_and_normal_login_are_separate(db, anonymous):
    make_user(db, "admin")
    make_user(db, "teacher")
    admin = {"email": "admin@example.com", "password": PASSWORD}
    teacher = {"email": "teacher@example.com", "password": PASSWORD}
    assert anonymous.post("/api/auth/login", json=admin).status_code == 401
    assert anonymous.post("/api/auth/admin-login", json=teacher).status_code == 401
    assert anonymous.post("/api/auth/admin-login", json=admin).status_code == 200


def test_account_locks_after_repeated_failures(db, anonymous):
    make_user(db, "student")
    for _ in range(5):
        wrong = {"email": "student@example.com", "password": "wrong"}
        assert anonymous.post("/api/auth/login", json=wrong).status_code == 401
    right = {"email": "student@example.com", "password": PASSWORD}
    assert anonymous.post("/api/auth/login", json=right).status_code == 401
    assert db.scalar(select(AuditLog).where(AuditLog.action == "account locked"))


def test_login_is_rate_limited_by_address(anonymous):
    codes = {anonymous.post("/api/auth/login", json={"email": "x@example.com", "password": "x"}).status_code
             for _ in range(125)}
    assert 429 in codes


def test_session_cookie_is_protected_and_only_its_hash_is_stored(db, anonymous):
    make_user(db, "student")
    response = anonymous.post("/api/auth/login", json={"email": "student@example.com", "password": PASSWORD})
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie
    assert db.scalar(select(LoginSession)).token_hash not in cookie


def test_changes_need_the_csrf_header(student):
    del student.headers["X-Requested-With"]
    assert student.post("/api/auth/logout").status_code == 403


def test_logout_ends_the_session(student):
    cookie = student.cookies["judge_session"]
    student.post("/api/auth/logout")
    other = new_client()
    other.cookies.set("judge_session", cookie)
    assert other.get("/api/auth/me").json()["user"] is None


def test_admin_creates_edits_deactivates_and_deletes(db, admin, mail):
    body = {"name": "Sara", "email": "sara@example.com", "role": "teacher"}
    sara = admin.post("/api/admin/users", json=body).json()
    assert admin.post("/api/admin/users", json=body).status_code == 409
    run_jobs("mail")
    assert mail.messages[-1]["Subject"] == "You are invited to the Online Judge"
    set_password = {"token": token_from(mail), "password": PASSWORD}
    assert new_client().post("/api/auth/set-password", json=set_password).status_code == 200

    client = login("sara@example.com")
    assert admin.patch(f"/api/admin/users/{sara['id']}", json={"name": "Sara K"}).json()["name"] == "Sara K"
    assert admin.patch(f"/api/admin/users/{sara['id']}", json={"is_active": False}).status_code == 200
    assert client.get("/api/auth/me").json()["user"] is None  # thrown out at once
    credentials = {"email": "sara@example.com", "password": PASSWORD}
    assert new_client().post("/api/auth/login", json=credentials).status_code == 401
    assert admin.delete(f"/api/admin/users/{sara['id']}").status_code == 200
    assert admin.get("/api/admin/users", params={"q": "sara"}).json()["total"] == 0
    actions = {row["action"] for row in admin.get("/api/admin/audit").json()}
    assert {"created teacher", "edited account", "deactivated account", "deleted account"} <= actions


def test_admin_cannot_create_or_change_admins(db, admin):
    body = {"name": "Evil", "email": "evil@example.com", "role": "admin"}
    assert admin.post("/api/admin/users", json=body).status_code == 422
    own_id = db.scalar(select(User.id).where(User.role == "admin"))
    assert admin.delete(f"/api/admin/users/{own_id}").status_code == 403


def test_csv_import_reports_bad_lines(admin, mail):
    data = "name,email\nAli,ali@example.com\nBad,not-an-email\nAgain,ali@example.com\nSara,sara@example.com\n"
    result = admin.post("/api/admin/users/import", files={"file": ("s.csv", data)}).json()
    assert result["created"] == 2 and len(result["problems"]) == 2
    run_jobs("mail")
    assert {m["To"] for m in mail.messages} == {"ali@example.com", "sara@example.com"}
    assert admin.post("/api/admin/users/import", files={"file": ("s.csv", "a,b\n1,2\n")}).status_code == 400


def test_failed_email_never_blocks_and_is_logged(db, admin, mail):
    mail.broken = True
    body = {"name": "Sara", "email": "sara@example.com", "role": "student"}
    assert admin.post("/api/admin/users", json=body).status_code == 201
    run_jobs("mail")  # four attempts, then it gives up
    email = db.scalar(select(EmailLog))
    assert email.status == "failed" and email.error == "ConnectionRefusedError" and email.body == ""
    assert admin.get("/api/admin/status").json()["failed_jobs"][0]["kind"] == "send_email"


def test_sql_injection_in_search_is_harmless(admin):
    response = admin.get("/api/admin/users", params={"q": "' OR 1=1; DROP TABLE users; --"})
    assert response.status_code == 200 and response.json()["total"] == 0
    assert admin.get("/api/admin/users").json()["total"] == 1


def test_security_headers(anonymous):
    headers = anonymous.get("/api/auth/me").headers
    assert "frame-ancestors 'none'" in headers["content-security-policy"]
    assert headers["x-content-type-options"] == "nosniff" and headers["cache-control"] == "no-store"

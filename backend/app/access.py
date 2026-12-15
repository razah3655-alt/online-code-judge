"""Server-side access control. Every route passes through enforce_access, and a route not listed here is refused."""
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.security import session_user

COOKIE = "judge_session"
PUBLIC = {
    "/live", "/health", "/{path:path}",
    "/api/auth/me", "/api/auth/login", "/api/auth/admin-login", "/api/auth/logout", "/api/auth/register",
    "/api/auth/verify-email", "/api/auth/resend-verification", "/api/auth/forgot-password",
    "/api/auth/set-password",
}


def allowed_roles(path: str, method: str) -> set[str]:
    if path.startswith("/api/admin/"):
        return {"admin"}
    if path.startswith("/api/staff/"):
        # Admins can look at everything, but only the judge who owns something can change it.
        return {"teacher", "admin"} if method == "GET" else {"teacher"}
    if path.startswith("/api/student/"):
        return {"student"}
    return set()


def enforce_access(request: Request, db: Annotated[Session, Depends(get_db)]) -> None:
    path = request.scope["route"].path
    if path.startswith("/api/") and request.method != "GET":
        # A page on another website cannot add this header without permission, which stops CSRF.
        if request.headers.get("x-requested-with") != "judge":
            raise HTTPException(403, "Missing X-Requested-With header")
    request.state.user = user = None
    if path.startswith("/api/"):
        request.state.user = user = session_user(db, request.cookies.get(COOKIE))
    if path in PUBLIC:
        return
    if user is None:
        raise HTTPException(401, "Please log in")
    if user.role not in allowed_roles(path, request.method):
        raise HTTPException(403, "You do not have access to this")


def current_user(request: Request) -> User:
    return request.state.user


CurrentUser = Annotated[User, Depends(current_user)]
Db = Annotated[Session, Depends(get_db)]

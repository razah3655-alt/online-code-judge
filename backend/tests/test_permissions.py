"""Every route of the application against every wrong role. New routes are covered automatically."""
import pytest
from fastapi.routing import APIRoute

from app.access import PUBLIC, allowed_roles
from app.main import app

ROUTES = [(method, route.path) for route in app.routes if isinstance(route, APIRoute) for method in route.methods]
PROTECTED = [(method, path) for method, path in ROUTES if path not in PUBLIC]


def call(client, method, path):
    for name in ("user_id", "problem_id", "case_id", "proposal_id", "test_id", "enrolment_id", "submission_id"):
        path = path.replace("{" + name + "}", "1")
    assert "{" not in path
    return client.request(method, path)


def test_every_route_is_public_or_has_a_role():
    assert len(PROTECTED) > 45
    for method, path in PROTECTED:
        assert allowed_roles(path, method), f"{method} {path} has no access rule"


@pytest.mark.parametrize("method, path", PROTECTED)
def test_anonymous_is_refused(anonymous, method, path):
    assert call(anonymous, method, path).status_code == 401


@pytest.mark.parametrize("role", ["student", "teacher", "admin"])
def test_wrong_role_is_refused(request, role):
    client = request.getfixturevalue(role)
    checked = 0
    for method, path in PROTECTED:
        if role not in allowed_roles(path, method):
            assert call(client, method, path).status_code == 403, f"{role}: {method} {path}"
            checked += 1
    assert checked > 10


def test_unlisted_path_is_denied_by_default():
    assert allowed_roles("/api/something-new", "GET") == set()


def test_unknown_api_address_is_404_not_a_page(anonymous):
    assert anonymous.get("/api/nothing").status_code == 404

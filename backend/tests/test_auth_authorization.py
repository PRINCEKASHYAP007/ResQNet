"""Role-based authorisation: ``require_roles`` and ``CurrentUser``.

No role-protected endpoints exist yet (they arrive in later phases), so these
tests mount the dependencies on a small throw-away app. It uses the *same*
exception handlers and request-id middleware as the real application, so error
responses are checked in their real format.
"""

import pytest
from fastapi import Depends, FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from sqlalchemy import update
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.deps import CurrentUser, get_current_user, require_roles
from app.core.exceptions import http_exception_handler, validation_exception_handler
from app.db.session import get_db
from app.middleware.request_id import RequestIDMiddleware
from app.models import User, UserRole
from tests.auth_helpers import auth_headers, bearer, expired_token, make_login_user

ALL_ROLES = list(UserRole)

# route -> roles allowed to use it
ROUTES = {
    "/authenticated": set(UserRole),
    "/admin-only": {UserRole.ADMIN},
    "/coordinators": {UserRole.COORDINATOR, UserRole.ADMIN},
    "/responders": {UserRole.RESCUER, UserRole.COORDINATOR, UserRole.ADMIN},
    "/citizens-only": {UserRole.CITIZEN},
}


@pytest.fixture()
def rbac(session_factory):
    """A client for an app whose routes are guarded by the dependencies under test."""
    app = FastAPI()
    app.add_middleware(RequestIDMiddleware)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)

    @app.get("/authenticated")
    def authenticated(user: CurrentUser):
        return {"id": user.id, "role": user.role.value}

    @app.get("/admin-only")
    def admin_only(user: User = Depends(require_roles(UserRole.ADMIN))):
        return {"id": user.id, "role": user.role.value}

    @app.get("/coordinators")
    def coordinators(user: User = Depends(require_roles(UserRole.COORDINATOR, UserRole.ADMIN))):
        return {"id": user.id, "role": user.role.value}

    @app.get("/responders")
    def responders(
        user: User = Depends(
            require_roles(UserRole.RESCUER, UserRole.COORDINATOR, UserRole.ADMIN)
        ),
    ):
        return {"id": user.id, "role": user.role.value}

    @app.get("/citizens-only")
    def citizens_only(user: User = Depends(require_roles(UserRole.CITIZEN))):
        return {"id": user.id, "role": user.role.value}

    def override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


# --------------------------------------------------------------------------
# The permission matrix
# --------------------------------------------------------------------------


@pytest.mark.parametrize("path", sorted(ROUTES))
@pytest.mark.parametrize("role", ALL_ROLES, ids=[r.value for r in ALL_ROLES])
def test_role_is_allowed_or_forbidden_exactly_as_declared(rbac, db, role, path):
    user = make_login_user(db, role=role)

    response = rbac.get(path, headers=auth_headers(user))

    expected = 200 if role in ROUTES[path] else 403
    assert response.status_code == expected, f"{role.value} on {path}"
    if expected == 200:
        assert response.json() == {"id": user.id, "role": role.value}


# --------------------------------------------------------------------------
# Allowed / forbidden behaviour
# --------------------------------------------------------------------------


def test_role_dependency_allows_a_permitted_role(rbac, db):
    admin = make_login_user(db, role=UserRole.ADMIN)

    response = rbac.get("/admin-only", headers=auth_headers(admin))

    assert response.status_code == 200
    assert response.json()["id"] == admin.id


def test_role_dependency_rejects_a_forbidden_role_with_403(rbac, db):
    citizen = make_login_user(db, role=UserRole.CITIZEN)

    response = rbac.get("/admin-only", headers=auth_headers(citizen))

    assert response.status_code == 403
    body = response.json()
    assert body["error"]["code"] == "HTTP_ERROR"
    assert body["error"]["message"] == "You do not have permission to perform this action"
    assert body["request_id"]


def test_403_does_not_reveal_which_roles_would_be_allowed(rbac, db):
    citizen = make_login_user(db, role=UserRole.CITIZEN)

    text = rbac.get("/admin-only", headers=auth_headers(citizen)).text.lower()

    assert "admin" not in text
    assert "coordinator" not in text


def test_multi_role_dependency_admits_each_listed_role(rbac, db):
    for role in (UserRole.RESCUER, UserRole.COORDINATOR, UserRole.ADMIN):
        user = make_login_user(db, role=role)
        assert rbac.get("/responders", headers=auth_headers(user)).status_code == 200


def test_authenticated_only_route_admits_any_role(rbac, db):
    for role in ALL_ROLES:
        user = make_login_user(db, role=role)
        assert rbac.get("/authenticated", headers=auth_headers(user)).status_code == 200


# --------------------------------------------------------------------------
# 401 (who are you?) versus 403 (not allowed)
# --------------------------------------------------------------------------


@pytest.mark.parametrize("path", sorted(ROUTES))
def test_no_token_is_401_not_403_on_every_protected_route(rbac, path):
    response = rbac.get(path)

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize("path", sorted(ROUTES))
def test_invalid_token_is_401_on_every_protected_route(rbac, path):
    assert rbac.get(path, headers=bearer("not-a-token")).status_code == 401


def test_expired_token_is_401_even_for_an_admin(rbac, db):
    admin = make_login_user(db, role=UserRole.ADMIN)

    assert rbac.get("/admin-only", headers=bearer(expired_token(admin.id))).status_code == 401


def test_inactive_admin_with_a_valid_token_is_401(rbac, db):
    admin = make_login_user(db, role=UserRole.ADMIN, is_active=False)

    assert rbac.get("/admin-only", headers=auth_headers(admin)).status_code == 401


# --------------------------------------------------------------------------
# Roles are read from the database, never from the token
# --------------------------------------------------------------------------


def test_demoting_an_admin_takes_effect_on_the_very_next_request(rbac, db):
    admin = make_login_user(db, role=UserRole.ADMIN)
    headers = auth_headers(admin)
    assert rbac.get("/admin-only", headers=headers).status_code == 200

    db.execute(update(User).where(User.id == admin.id).values(role=UserRole.CITIZEN))
    db.commit()

    assert rbac.get("/admin-only", headers=headers).status_code == 403


def test_promoting_a_user_takes_effect_on_the_very_next_request(rbac, db):
    user = make_login_user(db, role=UserRole.CITIZEN)
    headers = auth_headers(user)
    assert rbac.get("/coordinators", headers=headers).status_code == 403

    db.execute(update(User).where(User.id == user.id).values(role=UserRole.COORDINATOR))
    db.commit()

    assert rbac.get("/coordinators", headers=headers).status_code == 200


def test_a_citizen_cannot_forge_an_admin_token(rbac, db):
    """A role claim in a token is meaningless: only the signature and the DB row count."""
    import jwt

    from app.core.config import get_settings

    citizen = make_login_user(db, role=UserRole.CITIZEN)
    settings = get_settings()
    forged = jwt.encode(
        {"sub": str(citizen.id), "exp": 9_999_999_999, "role": "admin"},
        "the-attackers-guess-" + "x" * 50,
        algorithm=settings.jwt_algorithm,
    )
    genuine_with_role_claim = jwt.encode(
        {"sub": str(citizen.id), "exp": 9_999_999_999, "role": "admin"},
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )

    assert rbac.get("/admin-only", headers=bearer(forged)).status_code == 401
    # Even a correctly signed token that *claims* admin gets only what the DB row allows.
    assert rbac.get("/admin-only", headers=bearer(genuine_with_role_claim)).status_code == 403


# --------------------------------------------------------------------------
# The factory itself
# --------------------------------------------------------------------------


def test_require_roles_with_no_roles_is_a_definition_time_error():
    with pytest.raises(ValueError, match="at least one role"):
        require_roles()


@pytest.mark.parametrize("bad", ["superuser", "ADMIN", "", None, 3])
def test_require_roles_rejects_values_that_are_not_roles(bad):
    with pytest.raises(ValueError):
        require_roles(bad)


def test_require_roles_accepts_role_values_given_as_strings(rbac, db):
    """``require_roles("admin")`` is equivalent to ``require_roles(UserRole.ADMIN)``."""
    app = rbac.app

    @app.get("/string-role")
    def string_role(user: User = Depends(require_roles("admin"))):
        return {"id": user.id}

    admin = make_login_user(db, role=UserRole.ADMIN)
    citizen = make_login_user(db, role=UserRole.CITIZEN)

    assert rbac.get("/string-role", headers=auth_headers(admin)).status_code == 200
    assert rbac.get("/string-role", headers=auth_headers(citizen)).status_code == 403


def test_each_call_builds_an_independent_dependency():
    assert require_roles(UserRole.ADMIN) is not require_roles(UserRole.ADMIN)


def test_role_dependency_is_built_on_get_current_user():
    """Authentication always happens first, and only once, inside every role check."""
    from fastapi.dependencies.utils import get_dependant

    dependant = get_dependant(path="/x", call=require_roles(UserRole.ADMIN))

    assert [sub.call for sub in dependant.dependencies] == [get_current_user]

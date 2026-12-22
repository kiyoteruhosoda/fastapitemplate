from datetime import timedelta
from unittest.mock import patch

from fastapi.testclient import TestClient

from presentation.fastapi.middleware.csrf import CSRF_COOKIE, CSRF_HEADER
from shared.kernel.timestamps import utcnow
from tests.conftest import sign_in


def test_admin_users_require_permission(client: TestClient) -> None:
    client.cookies.clear()
    assert client.get("/api/admin/users").status_code == 401


def test_user_crud_and_role_scope(client: TestClient, other_client: TestClient, admin_headers: dict[str, str]) -> None:
    # Create
    response = client.post(
        "/api/admin/users",
        headers=admin_headers,
        json={
            "email": "member@example.com",
            "username": "member",
            "password": "member-pass-1",
            "roles": ["member"],
        },
    )
    assert response.status_code == 201, response.text
    user_id = response.json()["id"]
    assert response.json()["roles"] == ["member"]

    # The member role can only view items; admin endpoints give 403.
    # The session is a cookie, so another user is held by another client (ADR-0076 §4).
    member_headers = sign_in(other_client, "member@example.com", "member-pass-1")
    assert other_client.get("/api/items").status_code == 200
    assert other_client.post("/api/items", headers=member_headers, json={"name": "x"}).status_code == 403
    assert other_client.get("/api/admin/users").status_code == 403

    # Update (deactivate)
    response = client.put(
        f"/api/admin/users/{user_id}",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert response.status_code == 200
    assert response.json()["is_active"] is False

    # Delete
    assert client.delete(f"/api/admin/users/{user_id}", headers=admin_headers).status_code == 204
    users = client.get("/api/admin/users", headers=admin_headers).json()
    assert all(u["id"] != user_id for u in users)


def test_admin_can_reset_another_users_password(client: TestClient, admin_headers: dict[str, str]) -> None:
    """Password override by a holder of `user:manage`.

    The recovery path when locked out in an environment with email sending disabled
    (`docs/OPERATIONS.md` section 「管理者がパスワードを忘れてサインインできないとき」).
    """
    created = client.post(
        "/api/admin/users",
        headers=admin_headers,
        json={
            "email": "locked-out@example.com",
            "username": "locked-out",
            "password": "forgotten-pass-1",
            "roles": ["member"],
        },
    )
    assert created.status_code == 201, created.text
    user_id = created.json()["id"]

    response = client.put(
        f"/api/admin/users/{user_id}",
        headers=admin_headers,
        json={"password": "recovered-pass-1"},
    )
    assert response.status_code == 200, response.text

    def login(password: str) -> int:
        return client.post(
            "/api/auth/login",
            json={"email": "locked-out@example.com", "password": password},
        ).status_code

    assert login("recovered-pass-1") == 200
    assert login("forgotten-pass-1") == 401


def test_duplicate_email_rejected(client: TestClient, admin_headers: dict[str, str]) -> None:
    response = client.post(
        "/api/admin/users",
        headers=admin_headers,
        json={
            "email": "admin@example.com",
            "username": "dup",
            "password": "whatever-123",
        },
    )
    assert response.status_code == 409


def test_unknown_role_rejected(client: TestClient, admin_headers: dict[str, str]) -> None:
    response = client.post(
        "/api/admin/users",
        headers=admin_headers,
        json={
            "email": "x@example.com",
            "username": "x",
            "password": "whatever-123",
            "roles": ["nonexistent"],
        },
    )
    assert response.status_code == 400


def test_a_suspended_user_cannot_reissue_tokens(
    client: TestClient, other_client: TestClient, admin_headers: dict[str, str]
) -> None:
    """Task #1387: switching roles used to hand a suspended user new tokens, again and again."""
    created = client.post(
        "/api/admin/users",
        headers=admin_headers,
        json={"email": "leaver@example.com", "username": "leaver", "password": "leaver-pass-1", "roles": ["member"]},
    )
    assert created.status_code == 201, created.text
    headers = sign_in(other_client, "leaver@example.com", "leaver-pass-1")
    assert other_client.post("/api/auth/switch-role", json={"role": None}, headers=headers).status_code == 200

    # The sign-in boundary is compared in whole seconds and answers "session_revoked" once a second has passed.
    # Put it before the sign-in, so that the check of the suspended user itself has to refuse
    earlier = utcnow() - timedelta(seconds=5)
    with patch("shared.infrastructure.models.user.utcnow", return_value=earlier):
        suspended = client.put(
            f"/api/admin/users/{created.json()['id']}", headers=admin_headers, json={"is_active": False}
        )
    assert suspended.status_code == 200

    # The first switch started a new session, with a new CSRF token
    headers = {CSRF_HEADER: other_client.cookies[CSRF_COOKIE]}
    refused = other_client.post("/api/auth/switch-role", json={"role": None}, headers=headers)
    assert refused.status_code == 401
    assert refused.json()["detail"]["reason"] == "user_inactive"


def test_suspending_ends_the_sign_ins_even_after_activating_again(
    client: TestClient, other_client: TestClient, admin_headers: dict[str, str]
) -> None:
    created = client.post(
        "/api/admin/users",
        headers=admin_headers,
        json={"email": "leaver@example.com", "username": "leaver", "password": "leaver-pass-1", "roles": ["member"]},
    )
    user_id = created.json()["id"]
    sign_in(other_client, "leaver@example.com", "leaver-pass-1")

    # The boundary is compared in whole seconds: suspend a few seconds after the sign-in
    later = utcnow() + timedelta(seconds=5)
    with patch("shared.infrastructure.models.user.utcnow", return_value=later):
        for active in (False, True):
            changed = client.put(f"/api/admin/users/{user_id}", headers=admin_headers, json={"is_active": active})
            assert changed.status_code == 200

    # The sign-in from before the suspension does not come back by itself
    refreshed = other_client.post("/api/auth/refresh", headers={CSRF_HEADER: other_client.cookies[CSRF_COOKIE]})
    assert refreshed.status_code == 401

"""Per-tenant entrances (ADR-0079 §1 decision 8, ADR-0079 §4).

- Password: ``/t/<slug>/login`` searches within that tenant. The unnamed entrance serves people
    outside any tenant, and that tenant when there is only one
- Email addresses are unique only within a tenant (the same person may exist in another tenant)
- SSO: both the redirect target and the return receiver are the issuer and client of the tenant chosen at the entrance
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Any

import pytest
import sqlalchemy as sa
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from werkzeug.security import generate_password_hash

from bounded_contexts.identity_federation.domain.services.oidc_provider_gateway import (
    AuthorizationRequest,
    CodeExchange,
)
from bounded_contexts.identity_federation.presentation import dependencies
from shared.domain.auth import master_data
from shared.infrastructure.models import Role, Tenant, User
from shared.infrastructure.tenant_directory import DEFAULT_TENANT_SLUG, tenant_of_slug
from tests.conftest import register_issuer, sign_in

_SHARED_EMAIL = "same.person@example.com"
_PASSWORD = "same-person-password-1"
_DEFAULT_ISSUER = "https://idp.example.test/default"
_ACME_ISSUER = "https://idp.example.test/acme"


def _add_tenant(engine: sa.Engine, slug: str, *, issuer: str | None = None) -> int:
    with sessionmaker(bind=engine)() as session:
        tenant = Tenant(slug=slug, display_name=slug.title(), issuer=issuer, client_id="acme-rp" if issuer else None)
        session.add(tenant)
        session.commit()
        return tenant.id


def _add_member(engine: sa.Engine, tenant_id: int, username: str) -> int:
    with sessionmaker(bind=engine)() as session:
        user = User(
            email=_SHARED_EMAIL,
            username=username,
            password_hash=generate_password_hash(_PASSWORD),
            is_active=True,
        )
        user.roles = [session.scalars(sa.select(Role).where(Role.name == "member")).one()]
        user.join(tenant_id)
        session.add(user)
        session.commit()
        return user.id


def _login(client: TestClient, tenant: str | None) -> int:
    body = {"email": _SHARED_EMAIL, "password": _PASSWORD, "tenant": tenant}
    return client.post("/api/auth/login", json=body).status_code


def _me(client: TestClient) -> str:
    return str(client.get("/api/auth/me").json()["username"])


def test_the_same_email_can_live_in_two_tenants(
    client: TestClient, admin_headers: dict[str, str], engine: sa.Engine
) -> None:
    acme = _add_tenant(engine, "acme")
    _add_member(engine, acme, "acme-person")
    created = client.post(
        "/api/admin/users",
        json={"email": _SHARED_EMAIL, "username": "default-person", "password": _PASSWORD, "roles": ["member"]},
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    # Within the same tenant they clash
    again = client.post(
        "/api/admin/users",
        json={"email": _SHARED_EMAIL, "username": "twice", "password": _PASSWORD, "roles": ["member"]},
        headers=admin_headers,
    )
    assert again.status_code == 409


def test_the_entrance_decides_which_tenant_to_sign_in_to(
    client: TestClient, other_client: TestClient, engine: sa.Engine
) -> None:
    with sessionmaker(bind=engine)() as session:
        default_id = tenant_of_slug(session, DEFAULT_TENANT_SLUG)
    assert default_id is not None
    _add_member(engine, default_id, "default-person")
    _add_member(engine, _add_tenant(engine, "acme"), "acme-person")

    assert _login(client, "acme") == 200
    assert _me(client) == "acme-person"
    assert _login(other_client, "default") == 200
    assert _me(other_client) == "default-person"


def test_the_plain_entrance_serves_only_outsiders_once_there_are_two_tenants(
    client: TestClient, engine: sa.Engine, system_admin_headers: dict[str, str]
) -> None:
    """With two or more tenants, only people outside any tenant can sign in at the unnamed entrance."""
    _add_member(engine, _add_tenant(engine, "acme"), "acme-person")
    assert _login(client, None) == 401
    unknown = {"email": master_data.DEFAULT_ADMIN_EMAIL, "password": "x", "tenant": "nowhere"}
    assert client.post("/api/auth/login", json=unknown).status_code == 401
    # The system administrator can sign in at the unnamed entrance (the fixture signs in there)
    assert system_admin_headers


def test_the_plain_entrance_still_works_with_a_single_tenant(client: TestClient) -> None:
    """With only one tenant, the entrance works as before (ADR-0079 §1 decision 8)."""
    sign_in(client, master_data.DEFAULT_ADMIN_EMAIL, master_data.DEFAULT_ADMIN_PASSWORD)


# --- SSO ---------------------------------------------------------------------


@dataclass
class _StubGateway:
    """An IdP that records the redirect target and the partner that received the return."""

    exchanged_with: list[str]

    def authorization_url(self, request: AuthorizationRequest) -> str:
        return f"{request.provider.issuer}/authorize?state={request.state}&client_id={request.provider.client_id}"

    def exchange_code(self, exchange: CodeExchange) -> Mapping[str, Any]:
        self.exchanged_with.append(exchange.provider.issuer)
        return {"sub": "acme-subject", "email": "newcomer@acme.example", "email_verified": True, "name": "New"}


@pytest.fixture
def sso_client(engine: sa.Engine, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, _StubGateway]]:
    from presentation.fastapi.app import create_app

    monkeypatch.setenv("OIDC_ENABLED", "true")
    monkeypatch.setenv("OIDC_CLIENT_SECRET", "shhh")
    monkeypatch.setenv("OIDC_REDIRECT_URI", "https://app.example.test/api/auth/sso/callback")
    monkeypatch.setenv("OIDC_AUTO_PROVISION", "true")
    monkeypatch.setenv("OIDC_DEFAULT_ROLES", "member")
    register_issuer(_DEFAULT_ISSUER)
    _add_tenant(engine, "acme", issuer=_ACME_ISSUER)
    _add_tenant(engine, "local-only")
    gateway = _StubGateway(exchanged_with=[])
    app: FastAPI = create_app()
    app.dependency_overrides[dependencies.oidc_gateway] = lambda: gateway
    with TestClient(app) as client:
        yield client, gateway


def test_the_sso_button_belongs_to_the_chosen_tenant(sso_client: tuple[TestClient, _StubGateway]) -> None:
    client, _ = sso_client
    assert client.get("/api/auth/sso/provider", params={"tenant": "acme"}).json()["enabled"] is True
    # Not shown for tenants without SSO or at the tenant-agnostic entrance (when there are two or more)
    assert client.get("/api/auth/sso/provider", params={"tenant": "local-only"}).json()["enabled"] is False
    assert client.get("/api/auth/sso/provider").json()["enabled"] is False


def test_a_round_trip_stays_with_the_tenant_it_started_in(
    sso_client: tuple[TestClient, _StubGateway], engine: sa.Engine
) -> None:
    client, gateway = sso_client
    started = client.get("/api/auth/sso/login", params={"tenant": "acme"}, follow_redirects=False)
    location = started.headers["location"]
    assert location.startswith(f"{_ACME_ISSUER}/authorize")
    assert "client_id=acme-rp" in location
    state = location.split("state=")[1].split("&")[0]

    # Even if the tenant is rewritten in the return URL, the receiver is the tenant that started it
    done = client.get(
        "/api/auth/sso/callback", params={"code": "c", "state": state, "tenant": "default"}, follow_redirects=False
    )
    assert done.status_code == 303, done.text
    assert gateway.exchanged_with == [_ACME_ISSUER]
    with sessionmaker(bind=engine)() as session:
        newcomer = session.scalars(sa.select(User).where(User.email == "newcomer@acme.example")).one()
        acme = session.scalars(sa.select(Tenant).where(Tenant.slug == "acme")).one()
        assert newcomer.tenant_id == acme.id


def test_a_failed_round_trip_returns_to_the_tenants_entrance(sso_client: tuple[TestClient, _StubGateway]) -> None:
    client, _ = sso_client
    started = client.get("/api/auth/sso/login", params={"tenant": "acme"}, follow_redirects=False)
    # The IdP echoes ``state`` on errors too (RFC 6749 §4.1.2.1); it picks the round trip's cookie (ADR-0110)
    state = started.headers["location"].split("state=")[1].split("&")[0]
    failed = client.get(
        "/api/auth/sso/callback", params={"error": "access_denied", "state": state}, follow_redirects=False
    )
    assert failed.headers["location"].startswith("/t/acme/login?sso_error=")


def test_a_declined_silent_attempt_returns_to_the_tenants_entrance(
    sso_client: tuple[TestClient, _StubGateway],
) -> None:
    """A declined no-button sign-in attempt (ADR-0077 §9) also returns, error-free, to the starting tenant's entrance.

    Returning to the common entrance would hide that tenant's IdP entrance when there are two or more tenants.
    """
    client, _ = sso_client
    started = client.get(
        "/api/auth/sso/login",
        params={"tenant": "acme", "prompt": "none", "redirect_to": "/items"},
        follow_redirects=False,
    )
    state = started.headers["location"].split("state=")[1].split("&")[0]
    back = client.get(
        "/api/auth/sso/callback", params={"error": "login_required", "state": state}, follow_redirects=False
    )
    assert back.headers["location"] == "/t/acme/login?sso_silent=declined&redirect_to=%2Fitems"

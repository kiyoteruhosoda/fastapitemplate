"""Diagnostic reports from the apps (ADR-0109, task #1141).

The receiving endpoint's contract with the apps (204 / 413 / 422, a resend stores nothing new), the
admin screen's reading and deletion, the machine endpoints, and that nothing crosses tenants.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import timedelta
from typing import Any
from uuid import uuid4

import pytest
import sqlalchemy as sa
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker
from werkzeug.security import generate_password_hash

from bounded_contexts.diagnostics.domain.limits import (
    LOG_STACK_TRACE_MAX_LENGTH,
    MAX_BODY_BYTES,
    MAX_LOG_LINES,
)
from bounded_contexts.diagnostics.infrastructure.diagnostic_report_model import DiagnosticReportModel
from bounded_contexts.diagnostics.presentation.retention_worker import purge_expired_diagnostics_once
from presentation.fastapi.services.token_service import create_machine_access_token
from shared.domain.auth import master_data
from shared.infrastructure.models import Role, Tenant, User
from shared.kernel.timestamps import utcnow
from tests.conftest import sign_in

_RECEIVE = "/api/app/diagnostics"


def _report(**overrides: Any) -> dict[str, Any]:
    report: dict[str, Any] = {
        "report_id": str(uuid4()),
        "reason": "crash",
        "comment": "Tapped save twice",
        "occurred_at": "2026-11-29T01:23:45.678Z",
        "app": {
            "name": "FlutterBase",
            "version": "1.20.3",
            "build_number": "287",
            "git_commit": "8658d23",
            "build_date": "2026-11-28T10:00:00Z",
            "flutter_version": "3.40.0",
            "dart_version": "3.10.0",
            "is_debug": False,
        },
        "device": {
            "platform": "android",
            "os_version": "Android 16 (SDK 36)",
            "model": "Pixel 9",
            "locale": "ja_JP",
            "time_zone": "Asia/Tokyo",
        },
        "installation_id": "install-1",
        "logs": [
            {
                "timestamp": "2026-11-29T01:23:40.000Z",
                "level": "error",
                "message": "Save failed",
                "error": "StateError: closed",
                "stack_trace": "#0 main (main.dart:1)",
            }
        ],
    }
    report.update(overrides)
    return report


def _send(client: TestClient, headers: dict[str, str], report: dict[str, Any]) -> int:
    return client.post(_RECEIVE, json=report, headers=headers).status_code


def _rows(engine: sa.Engine) -> list[DiagnosticReportModel]:
    with Session(engine) as session:
        return list(session.scalars(sa.select(DiagnosticReportModel)))


# --- Receiving ---------------------------------------------------------------------


def test_a_report_is_stored_with_its_sender_and_arrival(
    client: TestClient, admin_headers: dict[str, str], engine: sa.Engine
) -> None:
    before = utcnow()
    assert _send(client, admin_headers, _report()) == 204

    [row] = _rows(engine)
    assert row.reason == "crash"
    assert row.app_version == "1.20.3"
    assert row.device_model == "Pixel 9"
    assert row.log_count == 1
    assert row.logs[0]["message"] == "Save failed"
    assert row.logs[0]["timestamp"] == "2026-11-29T01:23:40Z"
    assert row.received_at >= before
    with Session(engine) as session:
        admin = session.scalars(sa.select(User).where(User.email == master_data.DEFAULT_ADMIN_EMAIL)).one()
        assert row.sender_user_id == admin.id


def test_a_resend_of_the_same_report_stores_nothing_new(
    client: TestClient, admin_headers: dict[str, str], engine: sa.Engine
) -> None:
    report = _report()
    assert _send(client, admin_headers, report) == 204
    assert _send(client, admin_headers, {**report, "comment": "changed"}) == 204

    [row] = _rows(engine)
    assert row.comment == "Tapped save twice"


def test_signing_in_is_required(client: TestClient) -> None:
    client.cookies.clear()
    assert client.post(_RECEIVE, json=_report()).status_code == 401


@pytest.mark.parametrize(
    "broken",
    [
        {"reason": "other"},
        {"report_id": "not-a-uuid"},
        {"occurred_at": "yesterday"},
        {"app": {"version": "1.0.0"}},
        {"device": {}},
        {"logs": [{"level": "info", "message": "no time"}]},
    ],
)
def test_a_report_out_of_the_contract_is_refused(
    client: TestClient, admin_headers: dict[str, str], broken: dict[str, Any]
) -> None:
    assert _send(client, admin_headers, _report(**broken)) == 422


def test_more_log_lines_than_the_limit_are_refused(client: TestClient, admin_headers: dict[str, str]) -> None:
    line = {"timestamp": "2026-11-29T01:23:40Z", "level": "info", "message": "x"}
    assert _send(client, admin_headers, _report(logs=[line] * MAX_LOG_LINES)) == 204
    assert _send(client, admin_headers, _report(logs=[line] * (MAX_LOG_LINES + 1))) == 422


def test_a_body_over_one_mebibyte_is_refused_before_it_is_parsed(
    client: TestClient, admin_headers: dict[str, str], engine: sa.Engine
) -> None:
    body = json.dumps(_report(comment="x" * MAX_BODY_BYTES))
    response = client.post(_RECEIVE, content=body, headers={**admin_headers, "Content-Type": "application/json"})
    assert response.status_code == 413
    assert response.json()["detail"] == {"error": "payload_too_large"}
    assert _rows(engine) == []


def test_a_chunked_body_over_the_limit_is_refused_too(client: TestClient, admin_headers: dict[str, str]) -> None:
    """Without ``Content-Length`` the bytes read so far are counted."""
    chunk = b"x" * (64 * 1024)

    def chunks() -> Iterator[bytes]:
        for _ in range(MAX_BODY_BYTES // len(chunk) + 1):
            yield chunk

    response = client.post(_RECEIVE, content=chunks(), headers={**admin_headers, "Content-Type": "application/json"})
    assert response.status_code == 413


def test_long_strings_are_cut_not_refused(client: TestClient, admin_headers: dict[str, str], engine: sa.Engine) -> None:
    line = {
        "timestamp": "2026-11-29T01:23:40Z",
        "level": "error",
        "message": "boom",
        "stack_trace": "s" * (LOG_STACK_TRACE_MAX_LENGTH + 10),
    }
    assert _send(client, admin_headers, _report(logs=[line], comment="c" * 2100)) == 204

    [row] = _rows(engine)
    assert len(row.logs[0]["stack_trace"] or "") == LOG_STACK_TRACE_MAX_LENGTH
    assert len(row.comment or "") == 2000


def test_unknown_fields_are_ignored(client: TestClient, admin_headers: dict[str, str]) -> None:
    assert _send(client, admin_headers, _report(battery=0.5)) == 204


# --- The admin screen ----------------------------------------------------------------


def test_the_list_is_newest_first_and_the_detail_has_everything(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    first, second = _report(comment="first"), _report(comment="second", reason="manual")
    _send(client, admin_headers, first)
    _send(client, admin_headers, second)

    listed = client.get("/api/admin/diagnostics").json()
    assert listed["total"] == 2
    assert [entry["comment"] for entry in listed["entries"]] == ["second", "first"]
    entry = listed["entries"][0]
    assert entry["sender_name"] == master_data.DEFAULT_ADMIN_USERNAME
    assert entry["received_at"].endswith("Z")
    assert "logs" not in entry

    detail = client.get(f"/api/admin/diagnostics/{entry['id']}").json()
    assert detail["report_id"] == second["report_id"]
    assert detail["device"]["time_zone"] == "Asia/Tokyo"
    assert detail["logs"][0]["stack_trace"] == "#0 main (main.dart:1)"


def test_deleting_is_recorded_in_the_audit_log(client: TestClient, admin_headers: dict[str, str]) -> None:
    _send(client, admin_headers, _report())
    report_id = client.get("/api/admin/diagnostics").json()["entries"][0]["id"]

    assert client.delete(f"/api/admin/diagnostics/{report_id}", headers=admin_headers).status_code == 204
    assert client.get(f"/api/admin/diagnostics/{report_id}").status_code == 404
    assert client.delete(f"/api/admin/diagnostics/{report_id}", headers=admin_headers).status_code == 404

    audits = client.get("/api/admin/audit-logs", params={"event_type": "diagnostic_report.deleted"}).json()
    assert [e["target_id"] for e in audits["entries"]] == [str(report_id)]


def test_a_member_cannot_read_the_reports(client: TestClient, admin_headers: dict[str, str]) -> None:
    created = client.post(
        "/api/admin/users",
        json={"email": "m@example.com", "username": "m", "password": "member-password-1", "roles": ["member"]},
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    member_headers = sign_in(client, "m@example.com", "member-password-1")

    # Anyone signed in may send one
    assert _send(client, member_headers, _report()) == 204
    assert client.get("/api/admin/diagnostics").status_code == 403


# --- Machines -------------------------------------------------------------------------


def _machine_headers(engine: sa.Engine, operations: frozenset[str]) -> dict[str, str]:
    with Session(engine) as session:
        admin = session.scalars(sa.select(User).where(User.email == master_data.DEFAULT_ADMIN_EMAIL)).one()
        token = create_machine_access_token(admin, client_id="claude", operations=operations)
    return {"Authorization": f"Bearer {token.token}"}


def test_machines_read_what_is_new_oldest_first(
    client: TestClient, admin_headers: dict[str, str], engine: sa.Engine
) -> None:
    first, second = _report(comment="first"), _report(comment="second")
    _send(client, admin_headers, first)
    _send(client, admin_headers, second)
    client.cookies.clear()
    machine = _machine_headers(engine, frozenset({"diagnostics:view"}))

    listed = client.get("/api/machine/diagnostics", headers=machine).json()
    assert [entry["comment"] for entry in listed["entries"]] == ["first", "second"]

    since = listed["entries"][1]["received_at"]
    newer = client.get("/api/machine/diagnostics", params={"since": since}, headers=machine).json()
    assert [entry["comment"] for entry in newer["entries"]] == ["second"]

    detail = client.get(f"/api/machine/diagnostics/{listed['entries'][0]['id']}", headers=machine)
    assert detail.status_code == 200
    assert detail.json()["logs"][0]["message"] == "Save failed"


def test_a_machine_without_the_operation_is_refused(
    client: TestClient, admin_headers: dict[str, str], engine: sa.Engine
) -> None:
    _send(client, admin_headers, _report())
    client.cookies.clear()
    machine = _machine_headers(engine, frozenset({"item:view"}))
    assert client.get("/api/machine/diagnostics", headers=machine).status_code == 403


def test_a_machine_cannot_send_a_report(client: TestClient, engine: sa.Engine) -> None:
    client.cookies.clear()
    machine = _machine_headers(engine, frozenset({"diagnostics:view"}))
    assert client.post(_RECEIVE, json=_report(), headers=machine).status_code == 403


# --- Tenants ----------------------------------------------------------------------------

_OTHER_EMAIL = "owner@other.example"
_OTHER_PASSWORD = "other-owner-password-1"


@pytest.fixture
def other(app: FastAPI, engine: sa.Engine) -> Iterator[tuple[TestClient, dict[str, str]]]:
    """The administrator of another tenant (a separate browser)."""
    with sessionmaker(bind=engine)() as session:
        tenant = Tenant(slug="other", display_name="Other")
        session.add(tenant)
        session.flush()
        owner = User(
            email=_OTHER_EMAIL,
            username="other-owner",
            password_hash=generate_password_hash(_OTHER_PASSWORD),
            is_active=True,
        )
        owner.roles = [session.scalars(sa.select(Role).where(Role.name == master_data.DEFAULT_ADMIN_ROLE)).one()]
        owner.join(tenant.id)
        session.add(owner)
        session.commit()
    with TestClient(app) as c:
        yield c, sign_in(c, _OTHER_EMAIL, _OTHER_PASSWORD, tenant="other")


def test_reports_stay_in_their_tenant(
    client: TestClient, admin_headers: dict[str, str], other: tuple[TestClient, dict[str, str]]
) -> None:
    report = _report()
    _send(client, admin_headers, report)
    report_id = client.get("/api/admin/diagnostics").json()["entries"][0]["id"]
    other_client, other_headers = other

    assert other_client.get("/api/admin/diagnostics").json() == {"entries": [], "total": 0}
    assert other_client.get(f"/api/admin/diagnostics/{report_id}").status_code == 404
    assert other_client.delete(f"/api/admin/diagnostics/{report_id}", headers=other_headers).status_code == 404
    # The same report_id from another tenant is a different report, not a resend
    assert _send(other_client, other_headers, report) == 204
    assert other_client.get("/api/admin/diagnostics").json()["total"] == 1


# --- Retention ---------------------------------------------------------------------------


def test_reports_past_the_retention_period_are_deleted(
    client: TestClient, admin_headers: dict[str, str], engine: sa.Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    _send(client, admin_headers, _report(comment="old"))
    _send(client, admin_headers, _report(comment="new"))
    with Session(engine) as session:
        old = session.scalars(sa.select(DiagnosticReportModel).where(DiagnosticReportModel.comment == "old")).one()
        old.received_at = utcnow() - timedelta(days=31)
        session.commit()

    purge_expired_diagnostics_once()
    assert [row.comment for row in _rows(engine)] == ["new"]

    monkeypatch.setenv("DIAGNOSTICS_RETENTION_DAYS", "0")
    with Session(engine) as session:
        new = session.scalars(sa.select(DiagnosticReportModel)).one()
        new.received_at = utcnow() - timedelta(days=3650)
        session.commit()
    purge_expired_diagnostics_once()
    assert [row.comment for row in _rows(engine)] == ["new"]

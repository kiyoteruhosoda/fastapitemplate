"""Integration tests for notification delivery and the in-app views (bell, top banner) (ADR-0081 §3)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from bounded_contexts.notification.domain.entities.device_token import DeviceToken
from bounded_contexts.notification.domain.entities.push_subscription import PushSubscription
from bounded_contexts.notification.domain.services.push_sender import (
    DevicePushSender,
    PushMessage,
    PushOutcome,
    PushSender,
)
from bounded_contexts.notification.presentation.dependencies import get_device_push_sender, get_push_sender
from tests.conftest import sign_in

_PASSWORD = "member-password-1"


def _create_member(client: TestClient, headers: dict[str, str], name: str) -> int:
    response = client.post(
        "/api/admin/users",
        json={"email": f"{name}@example.com", "username": name, "password": _PASSWORD, "roles": ["member"]},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return int(response.json()["id"])


def _send(client: TestClient, headers: dict[str, str], **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "title": "メンテナンスのお知らせ",
        "body": "今夜 22 時から止まります",
        "link_url": "/items",
        "channels": ["bell", "banner"],
        "audience": {"kind": "all"},
    }
    body.update(overrides)
    response = client.post("/api/admin/notifications", json=body, headers=headers)
    assert response.status_code == 201, response.text
    return dict(response.json())


class _FakePushSender(PushSender):
    def __init__(self, outcome: PushOutcome = PushOutcome.DELIVERED) -> None:
        self.outcome = outcome
        self.sent: list[tuple[str, PushMessage]] = []

    @property
    def enabled(self) -> bool:
        return True

    def public_key(self) -> str | None:
        return "BPublicKeyForTests"

    def send(self, subscription: PushSubscription, message: PushMessage) -> PushOutcome:
        self.sent.append((subscription.endpoint, message))
        return self.outcome


@pytest.fixture
def push_sender(client: TestClient) -> Iterator[_FakePushSender]:
    fake = _FakePushSender()
    client.app.dependency_overrides[get_push_sender] = lambda: fake  # type: ignore[attr-defined]
    yield fake
    client.app.dependency_overrides.pop(get_push_sender, None)  # type: ignore[attr-defined]


def test_everyone_finds_it_in_the_bell_and_can_read_it(
    client: TestClient, other_client: TestClient, admin_headers: dict[str, str]
) -> None:
    _create_member(client, admin_headers, "alice")
    sent = _send(client, admin_headers)
    assert sent["recipient_count"] == 2  # the administrator and alice
    notification_id = sent["notification"]["id"]  # type: ignore[index]

    alice = sign_in(other_client, "alice@example.com", _PASSWORD)
    inbox = other_client.get("/api/notifications").json()
    assert inbox["unread_count"] == 1
    [item] = inbox["items"]
    assert item["title"] == "メンテナンスのお知らせ"
    assert item["channels"] == ["banner", "bell"]
    assert item["link_url"] == "/items"
    assert item["read_at"] is None

    assert other_client.post(f"/api/notifications/{notification_id}/read", headers=alice).status_code == 204
    inbox = other_client.get("/api/notifications").json()
    assert inbox["unread_count"] == 0
    assert inbox["items"][0]["read_at"] is not None
    assert inbox["items"][0]["dismissed_at"] is None


def test_dismissing_the_banner_also_marks_it_read(client: TestClient, admin_headers: dict[str, str]) -> None:
    notification_id = _send(client, admin_headers)["notification"]["id"]  # type: ignore[index]

    assert client.post(f"/api/notifications/{notification_id}/dismiss", headers=admin_headers).status_code == 204

    [item] = client.get("/api/notifications").json()["items"]
    assert item["dismissed_at"] is not None
    assert item["read_at"] is not None


def test_read_all(client: TestClient, admin_headers: dict[str, str]) -> None:
    _send(client, admin_headers)
    _send(client, admin_headers, title="2 通目")

    assert client.post("/api/notifications/read-all", headers=admin_headers).status_code == 204
    assert client.get("/api/notifications").json()["unread_count"] == 0


def test_a_banner_only_notice_does_not_count_in_the_bell(client: TestClient, admin_headers: dict[str, str]) -> None:
    _send(client, admin_headers, channels=["banner"])

    inbox = client.get("/api/notifications").json()
    assert inbox["unread_count"] == 0
    assert len(inbox["items"]) == 1


def test_a_group_notice_reaches_only_its_members(
    client: TestClient, other_client: TestClient, admin_headers: dict[str, str]
) -> None:
    alice = _create_member(client, admin_headers, "alice")
    _create_member(client, admin_headers, "bob")
    group = client.post("/api/admin/groups", json={"name": "経理", "member_ids": [alice]}, headers=admin_headers).json()

    sent = _send(client, admin_headers, audience={"kind": "group", "target_id": group["id"]})
    assert sent["recipient_count"] == 1

    sign_in(other_client, "bob@example.com", _PASSWORD)
    assert other_client.get("/api/notifications").json()["items"] == []
    sign_in(other_client, "alice@example.com", _PASSWORD)
    assert len(other_client.get("/api/notifications").json()["items"]) == 1


def test_a_personal_notice(client: TestClient, other_client: TestClient, admin_headers: dict[str, str]) -> None:
    alice = _create_member(client, admin_headers, "alice")

    sent = _send(client, admin_headers, audience={"kind": "user", "target_id": alice})
    assert sent["recipient_count"] == 1

    assert client.get("/api/notifications").json()["items"] == []  # does not reach the administrator
    sign_in(other_client, "alice@example.com", _PASSWORD)
    assert len(other_client.get("/api/notifications").json()["items"]) == 1


def test_someone_elses_notice_cannot_be_touched(
    client: TestClient, other_client: TestClient, admin_headers: dict[str, str]
) -> None:
    alice = _create_member(client, admin_headers, "alice")
    _create_member(client, admin_headers, "bob")
    notification_id = _send(client, admin_headers, audience={"kind": "user", "target_id": alice})["notification"][
        "id"  # type: ignore[index]
    ]

    bob = sign_in(other_client, "bob@example.com", _PASSWORD)
    response = other_client.post(f"/api/notifications/{notification_id}/read", headers=bob)
    assert response.status_code == 404
    assert response.json()["detail"]["error"] == "notification_not_found"


@pytest.mark.parametrize(
    ("overrides", "status_code", "error"),
    [
        ({"link_url": "javascript:alert(1)"}, 400, "link_not_allowed"),
        ({"link_url": "//evil.example/"}, 400, "link_not_allowed"),
        ({"audience": {"kind": "group", "target_id": 999}}, 404, "group_not_found"),
        ({"audience": {"kind": "user", "target_id": 999}}, 404, "user_not_found"),
        ({"audience": {"kind": "group"}}, 400, "audience_target_required"),
        ({"channels": ["push"]}, 400, "push_not_configured"),
    ],
)
def test_bad_notices_are_refused(
    client: TestClient, admin_headers: dict[str, str], overrides: dict[str, object], status_code: int, error: str
) -> None:
    body: dict[str, object] = {"title": "x", "channels": ["bell"], "audience": {"kind": "all"}, **overrides}
    response = client.post("/api/admin/notifications", json=body, headers=admin_headers)
    assert response.status_code == status_code, response.text
    assert response.json()["detail"]["error"] == error


def test_an_empty_group_is_refused(client: TestClient, admin_headers: dict[str, str]) -> None:
    group = client.post("/api/admin/groups", json={"name": "空"}, headers=admin_headers).json()

    response = client.post(
        "/api/admin/notifications",
        json={"title": "x", "channels": ["bell"], "audience": {"kind": "group", "target_id": group["id"]}},
        headers=admin_headers,
    )
    assert response.status_code == 400
    assert response.json()["detail"]["error"] == "no_recipients"


def test_members_cannot_send(client: TestClient, other_client: TestClient, admin_headers: dict[str, str]) -> None:
    _create_member(client, admin_headers, "alice")
    alice = sign_in(other_client, "alice@example.com", _PASSWORD)

    body = {"title": "x", "channels": ["bell"], "audience": {"kind": "all"}}
    assert other_client.post("/api/admin/notifications", json=body, headers=alice).status_code == 403
    assert other_client.get("/api/admin/notifications").status_code == 403


def test_the_history_counts_recipients_and_readers(client: TestClient, admin_headers: dict[str, str]) -> None:
    _create_member(client, admin_headers, "alice")
    notification_id = _send(client, admin_headers)["notification"]["id"]  # type: ignore[index]
    client.post(f"/api/notifications/{notification_id}/read", headers=admin_headers)

    [sent] = client.get("/api/admin/notifications").json()
    assert sent["recipient_count"] == 2
    assert sent["read_count"] == 1
    assert sent["audience"] == {"kind": "all", "target_id": None}


def test_sending_is_audited(client: TestClient, admin_headers: dict[str, str]) -> None:
    _send(client, admin_headers)

    events = client.get("/api/admin/audit-logs", params={"event_type": "notification.sent"}).json()
    [event] = events["entries"]
    assert event["reason"] == "audience=all channels=banner,bell recipients=1"


def test_audience_options_list_groups_and_active_people(client: TestClient, admin_headers: dict[str, str]) -> None:
    alice = _create_member(client, admin_headers, "alice")
    client.post("/api/admin/groups", json={"name": "経理", "member_ids": [alice]}, headers=admin_headers)

    options = client.get("/api/admin/notifications/audiences").json()
    assert [(g["name"], g["member_count"]) for g in options["groups"]] == [("経理", 1)]
    assert {u["username"] for u in options["users"]} == {"admin", "alice"}


def test_a_sender_without_user_manage_sees_names_but_not_email_addresses(
    client: TestClient, other_client: TestClient, admin_headers: dict[str, str]
) -> None:
    """A name is enough to choose recipients. Email addresses only for those who manage users (nolumiatask #785)."""
    alice = _create_member(client, admin_headers, "alice")
    client.post("/api/admin/groups", json={"name": "経理", "member_ids": [alice]}, headers=admin_headers)
    role = client.post(
        "/api/admin/roles",
        json={"name": "announcer", "permissions": ["notification:send", "dashboard:view", "gui:view"]},
        headers=admin_headers,
    )
    assert role.status_code == 201, role.text
    created = client.post(
        "/api/admin/users",
        json={"email": "sender@example.com", "username": "sender", "password": _PASSWORD, "roles": ["announcer"]},
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    sign_in(other_client, "sender@example.com", _PASSWORD)

    options = other_client.get("/api/admin/notifications/audiences").json()
    assert "alice" in {u["username"] for u in options["users"]}
    assert {u["email"] for u in options["users"]} == {None}
    groups = other_client.get("/api/admin/groups").json()
    assert [(m["username"], m["email"]) for m in groups[0]["members"]] == [("alice", None)]

    # The administrator still sees it as before
    assert "alice@example.com" in {u["email"] for u in client.get("/api/admin/notifications/audiences").json()["users"]}
    assert client.get("/api/admin/groups").json()[0]["members"][0]["email"] == "alice@example.com"


# --- Device notifications ----------------------------------------------------------------

_ENDPOINT = "https://fcm.googleapis.com/fcm/send/device-1"
_KEYS = {"p256dh": "BKeyForTests", "auth": "authForTests"}


def test_push_is_off_without_a_key(client: TestClient, admin_headers: dict[str, str]) -> None:
    assert client.get("/api/notifications/push").json() == {
        "enabled": False,
        "public_key": None,
        "device_enabled": False,
    }
    response = client.post(
        "/api/notifications/push/subscribe", json={"endpoint": _ENDPOINT, "keys": _KEYS}, headers=admin_headers
    )
    assert response.status_code == 400
    assert response.json()["detail"]["error"] == "push_not_configured"


def test_a_subscribed_device_receives_the_push(
    client: TestClient, admin_headers: dict[str, str], push_sender: _FakePushSender
) -> None:
    assert client.get("/api/notifications/push").json() == {
        "enabled": True,
        "public_key": "BPublicKeyForTests",
        "device_enabled": False,
    }
    response = client.post(
        "/api/notifications/push/subscribe", json={"endpoint": _ENDPOINT, "keys": _KEYS}, headers=admin_headers
    )
    assert response.status_code == 204
    status = client.post("/api/notifications/push/status", json={"endpoint": _ENDPOINT}, headers=admin_headers)
    assert status.json() == {"subscribed": True}

    sent = _send(client, admin_headers, channels=["push"])

    assert sent["push_scheduled"] is True
    [(endpoint, message)] = push_sender.sent
    assert endpoint == _ENDPOINT
    assert message.title == "メンテナンスのお知らせ"
    assert message.link_url == "/items"
    # Device-only notifications show in neither the bell nor the top banner
    assert client.get("/api/notifications").json()["items"] == []


def test_a_gone_subscription_is_dropped(
    client: TestClient, admin_headers: dict[str, str], push_sender: _FakePushSender
) -> None:
    client.post("/api/notifications/push/subscribe", json={"endpoint": _ENDPOINT, "keys": _KEYS}, headers=admin_headers)
    push_sender.outcome = PushOutcome.GONE

    _send(client, admin_headers, channels=["push", "bell"])

    status = client.post("/api/notifications/push/status", json={"endpoint": _ENDPOINT}, headers=admin_headers)
    assert status.json() == {"subscribed": False}


def test_unsubscribing(client: TestClient, admin_headers: dict[str, str], push_sender: _FakePushSender) -> None:
    client.post("/api/notifications/push/subscribe", json={"endpoint": _ENDPOINT, "keys": _KEYS}, headers=admin_headers)

    response = client.post("/api/notifications/push/unsubscribe", json={"endpoint": _ENDPOINT}, headers=admin_headers)
    assert response.status_code == 204

    _send(client, admin_headers, channels=["push"])
    assert push_sender.sent == []


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://127.0.0.1:8000/api/admin/users",
        # https other than the push services (received from stg in task #738)
        "https://127.0.0.1:8000/",
        "https://db:3306/",
        "https://front.fastapitemplate-stg.svc.cluster.local:80/",
        "https://10.10.2.11:10910/",
        # Refuse a push-service name with a port other than 443, userinfo, or something appended after the name
        "https://fcm.googleapis.com:8443/fcm/send/x",
        "https://user@fcm.googleapis.com/fcm/send/x",
        "https://fcm.googleapis.com.attacker.example/fcm/send/x",
    ],
)
def test_an_endpoint_that_is_not_a_push_service_is_refused(
    client: TestClient, admin_headers: dict[str, str], push_sender: _FakePushSender, endpoint: str
) -> None:
    """The server POSTs to endpoint. Accepting non-push-service URLs would let it hit internal URLs (ADR-0083)."""
    response = client.post(
        "/api/notifications/push/subscribe", json={"endpoint": endpoint, "keys": _KEYS}, headers=admin_headers
    )
    assert response.status_code == 400
    assert response.json()["detail"]["error"] == "invalid_push_endpoint"


@pytest.mark.parametrize(
    "endpoint",
    [
        "https://fcm.googleapis.com/fcm/send/abc:APA91b",  # Chrome, Edge (Android)
        "https://updates.push.services.mozilla.com/wpush/v2/gAAAAA",  # Firefox
        "https://wns2-par02p.notify.windows.com/w/?token=BQYAAA",  # Edge（Windows）
        "https://web.push.apple.com/QGuQyavXutnMH",  # Safari
    ],
)
def test_real_browser_endpoints_are_accepted(
    client: TestClient, admin_headers: dict[str, str], push_sender: _FakePushSender, endpoint: str
) -> None:
    response = client.post(
        "/api/notifications/push/subscribe", json={"endpoint": endpoint, "keys": _KEYS}, headers=admin_headers
    )
    assert response.status_code == 204, response.text


def test_signing_in_is_required(client: TestClient) -> None:
    assert client.get("/api/notifications").status_code == 401


# --- Notifications to the phone app (FCM; ADR-0081 §5) ----------------------------------------


class _FakeDeviceSender(DevicePushSender):
    def __init__(self, outcome: PushOutcome = PushOutcome.DELIVERED) -> None:
        self.outcome = outcome
        self.sent: list[tuple[str, PushMessage]] = []
        #: Address kinds sent to (``token`` / ``fid``), in the same order as ``sent``.
        self.kinds: list[str] = []

    @property
    def enabled(self) -> bool:
        return True

    def send(self, device: DeviceToken, message: PushMessage) -> PushOutcome:
        self.sent.append((device.token, message))
        self.kinds.append(device.kind)
        return self.outcome


@pytest.fixture
def device_sender(client: TestClient) -> Iterator[_FakeDeviceSender]:
    fake = _FakeDeviceSender()
    client.app.dependency_overrides[get_device_push_sender] = lambda: fake  # type: ignore[attr-defined]
    yield fake
    client.app.dependency_overrides.pop(get_device_push_sender, None)  # type: ignore[attr-defined]


_DEVICE = "fcm-registration-token-for-tests"


def test_device_registration_is_off_without_a_key(client: TestClient, admin_headers: dict[str, str]) -> None:
    response = client.post("/api/notifications/device/register", json={"token": _DEVICE}, headers=admin_headers)
    assert response.status_code == 400
    assert response.json()["detail"]["error"] == "device_push_not_configured"


def test_a_registered_app_receives_the_push(
    client: TestClient, admin_headers: dict[str, str], device_sender: _FakeDeviceSender
) -> None:
    """Even without Web Push keys, "device notification" can be chosen with FCM alone."""
    assert client.get("/api/notifications/push").json()["device_enabled"] is True
    response = client.post("/api/notifications/device/register", json={"token": _DEVICE}, headers=admin_headers)
    assert response.status_code == 204

    sent = _send(client, admin_headers, channels=["push"])

    assert sent["push_scheduled"] is True
    [(token, message)] = device_sender.sent
    assert token == _DEVICE
    assert message.link_url == "/items"


def test_an_app_registered_by_installation_id_and_an_old_one_both_receive(
    client: TestClient, admin_headers: dict[str, str], device_sender: _FakeDeviceSender
) -> None:
    """During the migration, both new FID apps and old registration-token apps are sent to (ADR-0111)."""
    fid = "cZ1_a2B3c4D5e6F7g8H9iJ"
    new_app = client.post(
        "/api/notifications/device/register",
        json={"token": fid, "platform": "android", "kind": "fid"},
        headers=admin_headers,
    )
    old_app = client.post("/api/notifications/device/register", json={"token": _DEVICE}, headers=admin_headers)
    assert (new_app.status_code, old_app.status_code) == (204, 204)

    _send(client, admin_headers, channels=["push"])

    assert sorted(zip((token for token, _ in device_sender.sent), device_sender.kinds, strict=True)) == [
        (fid, "fid"),
        (_DEVICE, "token"),
    ]


def test_an_unknown_address_kind_is_refused(
    client: TestClient, admin_headers: dict[str, str], device_sender: _FakeDeviceSender
) -> None:
    response = client.post(
        "/api/notifications/device/register", json={"token": _DEVICE, "kind": "apns"}, headers=admin_headers
    )
    assert response.status_code == 422
    assert device_sender.sent == []


def test_an_unregistered_app_token_is_dropped(
    client: TestClient, admin_headers: dict[str, str], device_sender: _FakeDeviceSender
) -> None:
    client.post("/api/notifications/device/register", json={"token": _DEVICE}, headers=admin_headers)
    device_sender.outcome = PushOutcome.GONE
    _send(client, admin_headers, channels=["push"])
    device_sender.outcome = PushOutcome.DELIVERED
    device_sender.sent.clear()

    _send(client, admin_headers, channels=["push"])

    assert device_sender.sent == []


def test_signing_out_of_the_app_unregisters_it(
    client: TestClient, admin_headers: dict[str, str], device_sender: _FakeDeviceSender
) -> None:
    client.post("/api/notifications/device/register", json={"token": _DEVICE}, headers=admin_headers)
    response = client.post("/api/notifications/device/unregister", json={"token": _DEVICE}, headers=admin_headers)
    assert response.status_code == 204

    _send(client, admin_headers, channels=["push"])
    assert device_sender.sent == []


def test_the_same_phone_moves_to_whoever_signed_in_last(
    client: TestClient, other_client: TestClient, admin_headers: dict[str, str], device_sender: _FakeDeviceSender
) -> None:
    _create_member(client, admin_headers, "alice")
    client.post("/api/notifications/device/register", json={"token": _DEVICE}, headers=admin_headers)
    alice = sign_in(other_client, "alice@example.com", _PASSWORD)
    other_client.post("/api/notifications/device/register", json={"token": _DEVICE}, headers=alice)

    _send(client, admin_headers, channels=["push"], audience={"kind": "user", "target_id": 1})

    assert device_sender.sent == []

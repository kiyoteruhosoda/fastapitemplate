"""Register and remove device notification targets (browser subscriptions and mobile app tokens)."""

from __future__ import annotations

from bounded_contexts.notification.domain.entities.device_token import DeviceToken
from bounded_contexts.notification.domain.entities.push_subscription import PushSubscription
from bounded_contexts.notification.domain.exceptions import NotificationValidationError
from bounded_contexts.notification.domain.repositories.device_token_repository import IDeviceTokenRepository
from bounded_contexts.notification.domain.repositories.push_subscription_repository import (
    IPushSubscriptionRepository,
)
from bounded_contexts.notification.domain.services.push_sender import DevicePushSender, PushSender
from shared.kernel.outbound_destination import PUSH_SERVICE_HOST_SUFFIXES, DestinationRefusedError, check_https_url

#: Push service endpoints are hundreds of characters. Anything longer is not accepted as a subscription.
ENDPOINT_MAX_LENGTH = 1000
#: FCM registration tokens are about 150-200 characters. Anything longer is not accepted.
DEVICE_TOKEN_MAX_LENGTH = 4096
#: Accepted device platforms.
DEVICE_PLATFORMS = frozenset({"android"})
#: Address kinds (ADR-0111). Older apps that send no ``kind`` mean ``token``.
DEVICE_ADDRESS_KINDS = frozenset({"token", "fid"})
#: Keys are base64url: p256dh is 87 characters, auth 22. Cut off with some margin.
KEY_MAX_LENGTH = 255


class SubscribeToPush:
    def __init__(self, subscriptions: IPushSubscriptionRepository, sender: PushSender) -> None:
        self._subscriptions = subscriptions
        self._sender = sender

    def execute(self, user_id: int, endpoint: str, p256dh: str, auth: str) -> None:
        if not self._sender.enabled:
            raise NotificationValidationError("push_not_configured")
        # ⚠ The endpoint is where this server POSTs. Accept only browser push service hosts (443).
        #   Accepting others would let a user make the server hit the home LAN or cluster internals (ADR-0083)
        if len(endpoint) > ENDPOINT_MAX_LENGTH:
            raise NotificationValidationError("invalid_push_endpoint")
        try:
            check_https_url(endpoint, allowed_host_suffixes=PUSH_SERVICE_HOST_SUFFIXES)
        except DestinationRefusedError as error:
            raise NotificationValidationError("invalid_push_endpoint") from error
        if not (0 < len(p256dh) <= KEY_MAX_LENGTH and 0 < len(auth) <= KEY_MAX_LENGTH):
            raise NotificationValidationError("invalid_push_keys")
        self._subscriptions.save(PushSubscription(user_id=user_id, endpoint=endpoint, p256dh=p256dh, auth=auth))


class UnsubscribeFromPush:
    def __init__(self, subscriptions: IPushSubscriptionRepository) -> None:
        self._subscriptions = subscriptions

    def execute(self, user_id: int, endpoint: str) -> None:
        self._subscriptions.remove(user_id, endpoint)


class RegisterDevice:
    """Store the mobile app's FCM registration token (ADR-0081 §5)."""

    def __init__(self, devices: IDeviceTokenRepository, sender: DevicePushSender) -> None:
        self._devices = devices
        self._sender = sender

    def execute(self, user_id: int, token: str, platform: str, kind: str = "token") -> None:
        if not self._sender.enabled:
            raise NotificationValidationError("device_push_not_configured")
        token = token.strip()
        if not token or len(token) > DEVICE_TOKEN_MAX_LENGTH:
            raise NotificationValidationError("invalid_device_token")
        if platform not in DEVICE_PLATFORMS:
            raise NotificationValidationError("unknown_platform")
        if kind not in DEVICE_ADDRESS_KINDS:
            raise NotificationValidationError("unknown_device_address_kind")
        self._devices.save(DeviceToken(user_id=user_id, token=token, platform=platform, kind=kind))


class UnregisterDevice:
    def __init__(self, devices: IDeviceTokenRepository) -> None:
        self._devices = devices

    def execute(self, user_id: int, token: str) -> None:
        self._devices.remove(user_id, token.strip())

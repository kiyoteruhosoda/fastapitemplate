from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DeviceToken:
    """Notification target for one installed mobile app (ADR-0081 §5, ADR-0111).

    The address is either an FCM registration token or a Firebase Installation ID (FID), told
    apart by ``kind``. FCM issues both per device the app is installed on; they change when the
    app is reinstalled or its data is cleared. It identifies the device (same role as Web Push's
    ``endpoint``). The ``token`` field keeps its name but may hold an FID.
    """

    user_id: int
    token: str
    #: Only ``android`` for now. Kept so iOS can be told apart when it is added.
    platform: str = "android"
    #: Address kind: ``token`` (registration token, apps up to firebase_messaging 16) or
    #: ``fid`` (Firebase Installation ID, apps from 17). Decides the field the message is sent with.
    kind: str = "token"

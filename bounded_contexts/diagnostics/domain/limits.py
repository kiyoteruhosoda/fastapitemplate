"""Size limits of a diagnostic report (the contract with the apps; ADR-0109).

The body and the number of log lines are hard limits (413 / 422). Strings longer than their limit
are cut, not refused: a crash report must not be lost because one stack trace was long. The apps cut
``message`` to 4000 and ``stack_trace`` to 16000 characters before sending, so cutting here only
applies to apps that skip that.
"""

from __future__ import annotations

#: Largest accepted request body (bytes). Larger bodies get 413
MAX_BODY_BYTES = 1024 * 1024
#: Largest number of log lines in one report. More gets 422
MAX_LOG_LINES = 2000

COMMENT_MAX_LENGTH = 2000
LOG_LEVEL_MAX_LENGTH = 16
LOG_MESSAGE_MAX_LENGTH = 4000
LOG_ERROR_MAX_LENGTH = 4000
LOG_STACK_TRACE_MAX_LENGTH = 16000

APP_NAME_MAX_LENGTH = 100
APP_VERSION_MAX_LENGTH = 50
APP_BUILD_NUMBER_MAX_LENGTH = 50
APP_GIT_COMMIT_MAX_LENGTH = 64
APP_BUILD_DATE_MAX_LENGTH = 64
APP_TOOLCHAIN_MAX_LENGTH = 100

DEVICE_PLATFORM_MAX_LENGTH = 32
DEVICE_OS_VERSION_MAX_LENGTH = 200
DEVICE_MODEL_MAX_LENGTH = 200
DEVICE_LOCALE_MAX_LENGTH = 35
DEVICE_TIME_ZONE_MAX_LENGTH = 64

INSTALLATION_ID_MAX_LENGTH = 100
REPORT_ID_LENGTH = 36


def clip(text: str, limit: int) -> str:
    """Cut *text* to *limit* characters."""
    return text[:limit]


def clip_optional(text: str | None, limit: int) -> str | None:
    return None if text is None else text[:limit]


__all__ = [
    "APP_BUILD_DATE_MAX_LENGTH",
    "APP_BUILD_NUMBER_MAX_LENGTH",
    "APP_GIT_COMMIT_MAX_LENGTH",
    "APP_NAME_MAX_LENGTH",
    "APP_TOOLCHAIN_MAX_LENGTH",
    "APP_VERSION_MAX_LENGTH",
    "COMMENT_MAX_LENGTH",
    "DEVICE_LOCALE_MAX_LENGTH",
    "DEVICE_MODEL_MAX_LENGTH",
    "DEVICE_OS_VERSION_MAX_LENGTH",
    "DEVICE_PLATFORM_MAX_LENGTH",
    "DEVICE_TIME_ZONE_MAX_LENGTH",
    "INSTALLATION_ID_MAX_LENGTH",
    "LOG_ERROR_MAX_LENGTH",
    "LOG_LEVEL_MAX_LENGTH",
    "LOG_MESSAGE_MAX_LENGTH",
    "LOG_STACK_TRACE_MAX_LENGTH",
    "MAX_BODY_BYTES",
    "MAX_LOG_LINES",
    "REPORT_ID_LENGTH",
    "clip",
    "clip_optional",
]

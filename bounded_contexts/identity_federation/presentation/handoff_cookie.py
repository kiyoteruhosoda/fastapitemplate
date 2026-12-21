"""Bind the SSO redemption ticket to the browser that came back from the IdP (ADR-0114 §4).

The ticket travels in a URL (``/login/sso?ticket=...``). On its own it would sign in whoever
presents it first: a URL that leaked could be redeemed elsewhere, and a ticket of the attacker's
own, opened in someone else's browser, would sign that person in as the attacker (login CSRF).
The return from the IdP therefore leaves a cookie that only that browser holds, and the exchange
asks for both.

- The cookie holds **a digest** of the ticket, never the ticket: the cookie alone redeems nothing.
- **One cookie per ticket**, named after it, so two sign-ins in flight do not overwrite each other
  (the same reason as ADR-0110).
- ``HttpOnly``; ``SameSite=Lax`` because it is set on the return from the IdP (a cross-site
  navigation). It lives as long as the ticket.
"""

from __future__ import annotations

import hashlib
import hmac
from collections.abc import Mapping

from fastapi import Response

from shared.kernel.settings.settings import settings

#: Prefix of the cookie name
COOKIE_PREFIX = "sso_ho"
#: Hex digits of the ticket digest that go into the name; the rest is the value
_NAME_DIGITS = 16


def _name_and_value(ticket: str) -> tuple[str, str]:
    digest = hashlib.sha256(ticket.encode()).hexdigest()
    return f"{COOKIE_PREFIX}_{digest[:_NAME_DIGITS]}", digest[_NAME_DIGITS:]


def issue(response: Response, ticket: str, *, path: str) -> None:
    """Leave the proof that this browser received ``ticket``."""
    name, value = _name_and_value(ticket)
    response.set_cookie(
        name,
        value,
        max_age=settings.oidc_login_ticket_ttl_seconds,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        path=path,
    )


def holds(cookies: Mapping[str, str], ticket: str) -> bool:
    """Whether the browser presenting ``ticket`` is the one it was handed to."""
    name, value = _name_and_value(ticket)
    return hmac.compare_digest(cookies.get(name, ""), value)


def clear(response: Response, ticket: str, *, path: str) -> None:
    response.delete_cookie(_name_and_value(ticket)[0], path=path)


__all__ = ["COOKIE_PREFIX", "clear", "holds", "issue"]

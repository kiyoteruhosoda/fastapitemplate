"""Where to go after a sign-in: only routes of this site (ADR-0077 §8)."""

from __future__ import annotations

import pytest

from bounded_contexts.identity_federation.domain.value_objects.redirect_target import DEFAULT_TARGET, RedirectTarget


def test_a_route_of_this_site_passes_with_its_query() -> None:
    assert RedirectTarget.parse("/items?q=a%2Fb").path == "/items?q=a%2Fb"


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "items",
        "https://evil.example/",
        "//evil.example/",
        "/\\evil.example/",
        # Browsers drop tabs and line breaks: these read as //evil.example (task #1387)
        "/\t/evil.example/",
        "/\n/evil.example/",
        "/\r/evil.example/",
        "/items\x00",
        "/items\x7f",
    ],
)
def test_anything_else_goes_to_the_default_entrance(value: str | None) -> None:
    assert RedirectTarget.parse(value).path == DEFAULT_TARGET

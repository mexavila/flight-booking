"""P7.1 — admin guard policy: token check, constant-time compare, disabled ⇒ 404.

`verify_admin_token` is the pure policy used by the FastAPI dependency; testing it
directly keeps the assertions about *behaviour* (not about dependency wiring).
"""

from __future__ import annotations

import pytest

from app.api.admin_guard import AdminDisabled, AdminUnauthorized, verify_admin_token
from app.config import Settings

TOKEN = "admin-dev-token"


def _settings(enabled: bool = True) -> Settings:
    return Settings(admin_enabled=enabled, admin_token=TOKEN)


def test_missing_token_is_unauthorized() -> None:
    with pytest.raises(AdminUnauthorized) as exc:
        verify_admin_token(_settings(), None)
    assert exc.value.status_code == 401
    assert exc.value.code == "ADMIN_UNAUTHORIZED"


def test_wrong_token_is_unauthorized() -> None:
    with pytest.raises(AdminUnauthorized):
        verify_admin_token(_settings(), "nope")


@pytest.mark.parametrize("token", ["", " "])
def test_blank_token_is_unauthorized(token: str) -> None:
    with pytest.raises(AdminUnauthorized):
        verify_admin_token(_settings(), token)


def test_correct_token_passes() -> None:
    verify_admin_token(_settings(), TOKEN)  # no raise


def test_disabled_admin_is_404() -> None:
    with pytest.raises(AdminDisabled) as exc:
        verify_admin_token(_settings(enabled=False), TOKEN)
    assert exc.value.status_code == 404
    assert exc.value.code == "ADMIN_DISABLED"


def test_disabled_admin_rejects_even_a_valid_token() -> None:
    with pytest.raises(AdminDisabled):
        verify_admin_token(_settings(enabled=False), TOKEN)


def test_compare_is_constant_time(monkeypatch: pytest.MonkeyPatch) -> None:
    """The token comparison must use hmac.compare_digest, never ==."""
    calls: list[tuple[str, str]] = []
    import hmac

    real = hmac.compare_digest

    def spy(a: str, b: str) -> bool:
        calls.append((a, b))
        return real(a, b)

    monkeypatch.setattr("app.api.admin_guard.hmac.compare_digest", spy)
    verify_admin_token(_settings(), TOKEN)
    assert calls == [(TOKEN, TOKEN)]


def test_settings_defaults() -> None:
    settings = Settings()
    assert settings.admin_enabled is True
    assert settings.admin_token
    assert settings.admin_lock_ttl_min_seconds == 5
    assert settings.admin_lock_ttl_max_seconds == 3600
    assert settings.simulation_interval_min_ms == 200
    assert settings.simulation_interval_max_ms == 10000

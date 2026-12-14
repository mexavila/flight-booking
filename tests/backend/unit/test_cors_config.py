"""CORS configuration: the SPA must reach the API from both localhost and 127.0.0.1."""

from app.config import Settings


def _settings(cors_origins: str) -> Settings:  # noqa: D401 - helper
    return Settings(cors_origins=cors_origins)


def test_cors_origin_list_splits_and_trims_entries() -> None:
    settings = _settings("http://localhost:5173, http://127.0.0.1:5173 ,")

    assert settings.cors_origin_list == ["http://localhost:5173", "http://127.0.0.1:5173"]


def test_default_cors_origins_include_both_loopback_hosts() -> None:
    default = Settings.model_fields["cors_origins"].default

    assert "http://localhost:5173" in default, default
    assert "http://127.0.0.1:5173" in default, default


def test_loopback_regex_matches_localhost_aliases() -> None:
    regex = Settings().cors_origin_regex
    assert regex is not None

    import re

    pattern = re.compile(regex)
    for origin in (
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://127.0.0.1",
        "http://[::1]:5173",
    ):
        assert pattern.fullmatch(origin), origin


def test_loopback_regex_rejects_foreign_sites() -> None:
    import re

    pattern = re.compile(Settings().cors_origin_regex or "")

    for origin in (
        "http://evil.com",
        "http://127.0.0.1.evil.com",
        "https://localhost.evil.com:5173",
        "http://192.168.1.10:5173",
    ):
        assert not pattern.fullmatch(origin), origin

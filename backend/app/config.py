"""Application configuration loaded from environment / .env files."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILES = (str(Path(__file__).resolve().parent.parent.parent / ".env"), ".env")

# Any site loopback port; the dev Vite server listens on 5173.
_LOCALHOST_ORIGIN_REGEX = r"https?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_ENV_FILES, extra="ignore")

    database_url: str = "postgresql+asyncpg://flight:flight@localhost:5432/flight"
    redis_url: str = "redis://localhost:6379/0"
    lock_ttl_seconds: int = 420
    max_seats_per_session: int = 4
    sweeper_interval_ms: int = 1000
    departure_check_interval_ms: int = 5000
    app_timezone: str = "America/Bogota"
    occupancy_coalesce_ms: int = 250
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    db_pool_size: int = 20
    db_max_overflow: int = 30
    db_pool_timeout: int = 30
    api_workers: int = 4

    # --- Admin panel (Phase 7): test tool, disabled in production ---
    admin_enabled: bool = True
    admin_token: str = "admin-dev-token"
    admin_lock_ttl_min_seconds: int = 5
    admin_lock_ttl_max_seconds: int = 3600
    simulation_interval_min_ms: int = 200
    simulation_interval_max_ms: int = 10000

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def cors_origin_regex(self) -> str | None:
        """Loopback origins (localhost, 127.0.0.1, [::1]) on any port are always allowed.

        A browser treats them as different origins, so a fixed list breaks the app
        when it is opened from `http://127.0.0.1:5173` instead of `localhost`.
        """
        return _LOCALHOST_ORIGIN_REGEX


@lru_cache
def get_settings() -> Settings:
    return Settings()

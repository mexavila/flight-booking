"""Admin guard (Phase 7): `X-Admin-Token` vs `ADMIN_TOKEN`, constant-time, 404 when disabled.

Admin routes are a **test tool**, never linked from the public UI and off in production
(`ADMIN_ENABLED=false`). Public REST and WebSockets stay anonymous and read-only.
"""

from __future__ import annotations

import hmac
from typing import Annotated

from fastapi import Depends, Header

from app.config import Settings, get_settings
from app.domain.errors import DomainError


class AdminDisabled(DomainError):
    """Admin area turned off: behave as if the routes did not exist."""

    code = "ADMIN_DISABLED"
    status_code = 404


class AdminUnauthorized(DomainError):
    code = "ADMIN_UNAUTHORIZED"
    status_code = 401


def verify_admin_token(settings: Settings, token: str | None) -> None:
    """Pure policy: raise AdminDisabled / AdminUnauthorized; never accept a blank token."""
    if not settings.admin_enabled:
        raise AdminDisabled("El panel de administración está deshabilitado")
    if not token or not hmac.compare_digest(token, settings.admin_token):
        raise AdminUnauthorized("Token de administración inválido")


def require_admin_token(
    token: Annotated[str | None, Header(alias="X-Admin-Token")] = None,
    settings: Annotated[Settings | None, Depends(get_settings)] = None,
) -> None:
    """FastAPI dependency guarding every `/api/admin/*` route."""
    verify_admin_token(settings or get_settings(), token)

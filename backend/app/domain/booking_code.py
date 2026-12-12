"""Booking code generator: `FB-` + 6 chars from an unambiguous base32 alphabet."""

from __future__ import annotations

import secrets

ALPHABET = "ABCDEFGHJKMNPQRSTVWXYZ23456789"
PREFIX = "FB-"


def random_code(length: int = 6) -> str:
    return PREFIX + "".join(secrets.choice(ALPHABET) for _ in range(length))

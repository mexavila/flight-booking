"""Payment port and mock gateway (approved by default; one card declines)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

DECLINED_CARD = "4000000000000002"


class PaymentDeclined(Exception):
    """Raised when the (mock) payment is rejected."""


@dataclass(frozen=True)
class CardDetails:
    number: str
    expiry: str  # MM/YY
    cvv: str


@dataclass(frozen=True)
class PaymentResult:
    approved: bool
    reference: str


class PaymentGateway(Protocol):
    async def charge(self, card: CardDetails, amount: int) -> PaymentResult: ...


def _digits_only(value: str) -> str:
    return "".join(ch for ch in value if ch.isdigit())


class MockPaymentGateway:
    """Deterministic mock: card 4000000000000002 is declined, everything else approved."""

    def __init__(self, now: datetime | None = None) -> None:
        self._fixed_now = now

    def _now(self) -> datetime:
        return self._fixed_now or datetime.now(UTC)

    async def charge(self, card: CardDetails, amount: int) -> PaymentResult:
        number = _digits_only(card.number)
        if number == DECLINED_CARD:
            raise PaymentDeclined("Pago rechazado")
        if not _valid_expiry(card.expiry, self._now()):
            raise PaymentDeclined("Tarjeta vencida")
        return PaymentResult(approved=True, reference=f"MOCK-{number[-4:]}-{amount}")


def _valid_expiry(expiry: str, now: datetime) -> bool:
    try:
        month_str, year_str = expiry.split("/")
        month = int(month_str)
        year = 2000 + int(year_str)
    except (ValueError, AttributeError):
        return False
    if not 1 <= month <= 12:
        return False
    return (year, month) >= (now.year, now.month)

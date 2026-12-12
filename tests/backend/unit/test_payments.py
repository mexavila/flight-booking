"""Unit tests for the mock payment gateway and expiry validation."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.domain.payments import CardDetails, MockPaymentGateway, PaymentDeclined, _valid_expiry

NOW = datetime(2026, 6, 15, tzinfo=UTC)


def _card(number: str = "4111111111111111", expiry: str = "12/30", cvv: str = "123") -> CardDetails:
    return CardDetails(number=number, expiry=expiry, cvv=cvv)


async def test_valid_card_is_approved() -> None:
    result = await MockPaymentGateway(now=NOW).charge(_card(), amount=500)
    assert result.approved is True
    assert result.reference.startswith("MOCK-")


async def test_declined_card_raises() -> None:
    with pytest.raises(PaymentDeclined):
        await MockPaymentGateway(now=NOW).charge(_card(number="4000000000000002"), amount=500)


async def test_declined_card_with_spaces_raises() -> None:
    with pytest.raises(PaymentDeclined):
        await MockPaymentGateway(now=NOW).charge(_card(number="4000 0000 0000 0002"), amount=500)


async def test_expired_card_raises() -> None:
    with pytest.raises(PaymentDeclined):
        await MockPaymentGateway(now=NOW).charge(_card(expiry="01/20"), amount=500)


async def test_same_month_expiry_is_valid() -> None:
    result = await MockPaymentGateway(now=NOW).charge(_card(expiry="06/26"), amount=500)
    assert result.approved is True


def test_valid_expiry_variants() -> None:
    assert _valid_expiry("12/30", NOW) is True
    assert _valid_expiry("13/30", NOW) is False
    assert _valid_expiry("bad", NOW) is False
    assert _valid_expiry("00/30", NOW) is False

"""Unit tests for checkout DTO validation and normalization."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.api.booking_schemas import CardIn, PassengerIn
from app.domain.ports import Clock


def _validation_message(error: ValidationError) -> str:
    detail = error.errors()[0]
    return str(detail.get("ctx", {}).get("error", detail["msg"]))


def _card(
    *,
    card_number: str = "4111111111111111",
    expiry: str = "12/26",
    cvv: str = "123",
    clock: Clock | None = None,
) -> CardIn:
    context = {"clock": clock} if clock is not None else None
    return CardIn.model_validate(
        {"card_number": card_number, "expiry": expiry, "cvv": cvv},
        context=context,
    )


def test_passenger_fields_are_normalized() -> None:
    passenger = PassengerIn(name="  María   José  ", email=" ANA@EXAMPLE.COM ")

    assert passenger.name == "María José"
    assert passenger.email == "ana@example.com"


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("", "Ingresa el nombre del pasajero."),
        ("A", "Usa solo letras (mínimo 2)."),
        ("Juan2", "Usa solo letras (mínimo 2)."),
        ("J@ne", "Usa solo letras (mínimo 2)."),
        ("A" * 61, "Usa solo letras (mínimo 2)."),
    ],
)
def test_passenger_name_rejects_invalid_values(name: str, expected: str) -> None:
    with pytest.raises(ValidationError) as error:
        PassengerIn(name=name, email="ana@example.com")

    assert _validation_message(error.value) == expected


@pytest.mark.parametrize(
    ("email", "expected"),
    [
        ("", "Ingresa tu correo."),
        ("bad", "Ingresa un correo válido, por ejemplo nombre@dominio.com."),
        ("ana@correo", "Ingresa un correo válido, por ejemplo nombre@dominio.com."),
        ("ana @example.com", "Ingresa un correo válido, por ejemplo nombre@dominio.com."),
        ("a..b@x.co", "Ingresa un correo válido, por ejemplo nombre@dominio.com."),
    ],
)
def test_passenger_email_rejects_invalid_values(email: str, expected: str) -> None:
    with pytest.raises(ValidationError) as error:
        PassengerIn(name="Ana", email=email)

    assert _validation_message(error.value) == expected


def test_card_number_is_normalized_to_digits() -> None:
    card = _card(card_number="4111-1111 1111-1111")

    assert card.card_number == "4111111111111111"
    assert card.to_domain().number == "4111111111111111"


@pytest.mark.parametrize(
    ("card_number", "expected"),
    [
        ("", "Ingresa el número de tarjeta."),
        ("411111111111111", "El número debe tener 16 dígitos."),
        ("41111111111111111", "El número debe tener 16 dígitos."),
    ],
)
def test_card_number_requires_exactly_sixteen_digits(
    card_number: str, expected: str
) -> None:
    with pytest.raises(ValidationError) as error:
        _card(card_number=card_number)

    assert _validation_message(error.value) == expected


@pytest.mark.parametrize(
    ("expiry", "expected"),
    [
        ("", "Ingresa el vencimiento."),
        ("5/26", "Usa el formato MM/YY."),
        ("00/26", "Mes inválido (01–12)."),
        ("13/26", "Mes inválido (01–12)."),
        ("11/26", "La tarjeta está vencida."),
        ("12/47", "Fecha de vencimiento no válida."),
    ],
)
def test_expiry_rejects_invalid_dates(
    fake_clock: FakeClock, expiry: str, expected: str
) -> None:
    with pytest.raises(ValidationError) as error:
        _card(expiry=expiry, clock=fake_clock)

    assert _validation_message(error.value) == expected


def test_expiry_is_valid_through_last_day_of_the_month(fake_clock: FakeClock) -> None:
    fake_clock.set(datetime(2027, 1, 1, 4, 59, 59, tzinfo=UTC))
    assert _card(expiry="12/26", clock=fake_clock).expiry == "12/26"

    fake_clock.set(datetime(2027, 1, 1, 5, 0, tzinfo=UTC))
    with pytest.raises(ValidationError) as error:
        _card(expiry="12/26", clock=fake_clock)
    assert _validation_message(error.value) == "La tarjeta está vencida."


@pytest.mark.parametrize(
    ("cvv", "expected"),
    [
        ("", "Ingresa el CVV."),
        ("12", "El CVV debe tener 3 o 4 dígitos."),
        ("12345", "El CVV debe tener 3 o 4 dígitos."),
    ],
)
def test_cvv_rejects_invalid_lengths(cvv: str, expected: str) -> None:
    with pytest.raises(ValidationError) as error:
        _card(cvv=cvv)

    assert _validation_message(error.value) == expected


@pytest.mark.parametrize("cvv", ["123", "1234"])
def test_cvv_accepts_three_or_four_digits(cvv: str) -> None:
    assert _card(cvv=cvv).cvv == cvv

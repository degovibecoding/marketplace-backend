"""Unit tests for Pydantic schemas (Step 6): Money, validation, AdminProductUpdate, ErrorResponse."""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas import (
    AdminProductUpdate,
    ErrorResponse,
    Money,
    ProductAttribute,
)
from app.schemas.admin_products import AdminProductCreate
from app.schemas.admin_sellers import AdminSellerCreate


def test_money_serialization_two_decimals() -> None:
    """Money.amount serializes to JSON as number with 2 decimal places."""
    m = Money(amount=Decimal("1999.90"), currency="RUB")
    data = m.model_dump()
    assert data["amount"] == 1999.9
    assert data["currency"] == "RUB"
    # Roundtrip
    m2 = Money(**data)
    assert m2.amount == Decimal("1999.9")


def test_money_currency_uppercase() -> None:
    """Currency is validated and stored as uppercase."""
    m = Money(amount=Decimal("10"), currency="rub")
    assert m.currency == "RUB"


def test_money_amount_positive_required() -> None:
    """Money.amount must be > 0."""
    with pytest.raises(ValidationError):
        Money(amount=Decimal("0"), currency="RUB")
    with pytest.raises(ValidationError):
        Money(amount=Decimal("-1"), currency="RUB")


def test_currency_three_chars() -> None:
    """Currency must be 3 chars (after strip/upper)."""
    Money(amount=Decimal("1"), currency="USD")
    with pytest.raises(ValidationError):
        Money(amount=Decimal("1"), currency="US")
    with pytest.raises(ValidationError):
        Money(amount=Decimal("1"), currency="USDD")


def test_rating_between_1_and_5() -> None:
    """Seller rating must be in [1, 5]."""
    AdminSellerCreate(name="S", rating=Decimal("1"))
    AdminSellerCreate(name="S", rating=Decimal("5"))
    AdminSellerCreate(name="S", rating=Decimal("3.5"))
    with pytest.raises(ValidationError):
        AdminSellerCreate(name="S", rating=Decimal("0.9"))
    with pytest.raises(ValidationError):
        AdminSellerCreate(name="S", rating=Decimal("5.1"))


def test_stock_non_negative() -> None:
    """Product stock must be >= 0."""
    AdminProductCreate(name="P", price=Money(amount=Decimal("1"), currency="RUB"), stock=0)
    AdminProductCreate(name="P", price=Money(amount=Decimal("1"), currency="RUB"), stock=10)
    with pytest.raises(ValidationError):
        AdminProductCreate(
            name="P",
            price=Money(amount=Decimal("1"), currency="RUB"),
            stock=-1,
        )


def test_admin_product_update_partial_does_not_override_missing_fields() -> None:
    """AdminProductUpdate: only provided fields are present; missing fields do not overwrite."""
    # Only name provided
    payload = AdminProductUpdate(name="New Name")
    assert payload.name == "New Name"
    assert payload.price is None
    assert payload.stock is None
    assert payload.attributes is None

    # Only stock provided
    payload2 = AdminProductUpdate(stock=5)
    assert payload2.name is None
    assert payload2.price is None
    assert payload2.stock == 5
    assert payload2.attributes is None

    # Empty body is valid (all None)
    payload3 = AdminProductUpdate()
    assert payload3.name is None
    assert payload3.price is None
    assert payload3.stock is None
    assert payload3.attributes is None


def test_admin_product_update_empty_name_becomes_none() -> None:
    """AdminProductUpdate: blank name is trimmed to None."""
    payload = AdminProductUpdate(name="   ")
    assert payload.name is None


def test_error_response_format() -> None:
    """ErrorResponse has error, message, optional details."""
    r = ErrorResponse(error="not_found", message="Product not found")
    assert r.error == "not_found"
    assert r.message == "Product not found"
    assert r.details is None

    r2 = ErrorResponse(
        error="validation_error",
        message="Invalid input",
        details={"field": "price"},
    )
    assert r2.details == {"field": "price"}

    data = r2.model_dump()
    assert "error" in data
    assert "message" in data
    assert data.get("details") == {"field": "price"}


def test_product_attribute_key_value_not_empty() -> None:
    """ProductAttribute key and value must be non-empty after trim."""
    ProductAttribute(key="Color", value="Red")
    with pytest.raises(ValidationError):
        ProductAttribute(key="", value="x")
    with pytest.raises(ValidationError):
        ProductAttribute(key="x", value="")

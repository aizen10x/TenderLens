
from decimal import Decimal

import pytest

from backend.app.core.units import (
    normalize_unit,
    convert_quantity,
    UnitConversionError,
)

from backend.app.core.leveled_price import (
    calculate_leveled_price,
    LeveledPriceError,
)


# ---------- UNIT TESTS ----------

def test_kg_to_metric_ton_conversion():
    result = convert_quantity(
        Decimal("10000"), "KG", "metric ton"
    )
    assert result == Decimal("10.000")


def test_metric_ton_to_kg_conversion():
    result = convert_quantity(
        Decimal("10"), "tonnes", "kg"
    )
    assert result == Decimal("10000")


def test_unit_aliases_are_normalized():
    assert normalize_unit("KGS") == "kg"
    assert normalize_unit("Bags") == "bag"
    assert normalize_unit("Cubic Meter") == "m3"


def test_incompatible_units_are_not_converted():
    with pytest.raises(UnitConversionError):
        convert_quantity(Decimal("10"), "bags", "kg")


def test_negative_quantity_is_rejected():
    with pytest.raises(UnitConversionError):
        convert_quantity(Decimal("-10"), "kg", "metric ton")


# ---------- LEVELED PRICE TESTS ----------

def test_unknown_adjustment_is_not_treated_as_zero():
    result = calculate_leveled_price(
        Decimal("100000"),
        [
            {
                "description": "Unknown transport cost",
                "source": "Unresolved",
                "low": None,
                "base": None,
                "high": None,
            }
        ],
    )

    assert result["leveled_low"] == Decimal("100000")
    assert result["leveled_base"] == Decimal("100000")
    assert result["leveled_high"] == Decimal("100000")
    assert result["is_partial"] is True
    assert result["price_status"] == "PARTIAL_LOWER_BOUND"
    assert "Unknown transport cost" in result["unresolved_items"]


def test_vendor_confirmed_adjustment_is_complete():
    result = calculate_leveled_price(
        Decimal("100000"),
        [
            {
                "description": "Confirmed transport cost",
                "source": "vendor-provided",
                "low": "5000",
                "base": "5000",
                "high": "5000",
            }
        ],
    )

    assert result["leveled_base"] == Decimal("105000")
    assert result["is_partial"] is False
    assert result["price_status"] == "COMPLETE"


def test_estimated_adjustment_is_partial():
    result = calculate_leveled_price(
        Decimal("100000"),
        [
            {
                "description": "Estimated transport cost",
                "source": "Estimated",
                "low": "4000",
                "base": "5000",
                "high": "6000",
            }
        ],
    )

    assert result["leveled_low"] == Decimal("104000")
    assert result["leveled_base"] == Decimal("105000")
    assert result["leveled_high"] == Decimal("106000")
    assert result["is_partial"] is True
    assert result["price_status"] == "PARTIAL_ESTIMATED"


def test_invalid_adjustment_range_is_rejected():
    with pytest.raises(LeveledPriceError):
        calculate_leveled_price(
            Decimal("100000"),
            [
                {
                    "description": "Invalid adjustment",
                    "source": "Estimated",
                    "low": "6000",
                    "base": "5000",
                    "high": "7000",
                }
            ],
        )


def test_negative_quoted_price_is_rejected():
    with pytest.raises(LeveledPriceError):
        calculate_leveled_price(Decimal("-1000"))


from decimal import Decimal

import pytest

from backend.app.core.risk_adjusted_cost import (
    calculate_risk_adjusted_true_cost,
    RiskAdjustedCostError,
)


def test_complete_leveled_price():
    price = {
        "leveled_low": Decimal("100000"),
        "leveled_base": Decimal("110000"),
        "leveled_high": Decimal("120000"),
        "unresolved_items": [],
        "estimated_items": [],
        "adjustments": [],
    }

    result = calculate_risk_adjusted_true_cost(price)

    assert result["cost_status"] == "COMPLETE"
    assert result["is_complete"] is True
    assert result["risk_adjusted_true_cost"]["low"] == Decimal("100000")
    assert result["risk_adjusted_true_cost"]["base"] == Decimal("110000")
    assert result["risk_adjusted_true_cost"]["high"] == Decimal("120000")


def test_estimated_cost_is_marked_partial():
    price = {
        "leveled_low": Decimal("100000"),
        "leveled_base": Decimal("110000"),
        "leveled_high": Decimal("120000"),
        "unresolved_items": [],
        "estimated_items": ["Scaffolding"],
        "adjustments": [],
    }

    result = calculate_risk_adjusted_true_cost(price)

    assert result["cost_status"] == "PARTIAL_ESTIMATED"
    assert result["is_complete"] is False
    assert "Scaffolding" in result["estimated_items"]


def test_unresolved_cost_has_no_high_estimate():
    price = {
        "leveled_low": Decimal("100000"),
        "leveled_base": Decimal("110000"),
        "leveled_high": Decimal("110000"),
        "unresolved_items": ["Transportation"],
        "estimated_items": [],
        "adjustments": [],
    }

    result = calculate_risk_adjusted_true_cost(price)

    assert result["cost_status"] == "PARTIAL_LOWER_BOUND"
    assert result["is_complete"] is False
    assert result["risk_adjusted_true_cost"]["high"] is None


def test_unknown_cost_is_never_treated_as_zero():
    price = {
        "leveled_low": Decimal("100000"),
        "leveled_base": Decimal("110000"),
        "leveled_high": Decimal("110000"),
        "unresolved_items": ["Transportation"],
        "estimated_items": [],
        "adjustments": [],
    }

    result = calculate_risk_adjusted_true_cost(price)

    assert result["risk_adjusted_true_cost"]["high"] is None
    assert "Transportation" in result["unresolved_items"]


def test_probability_analysis_is_not_invented():
    price = {
        "leveled_low": Decimal("100000"),
        "leveled_base": Decimal("110000"),
        "leveled_high": Decimal("120000"),
        "unresolved_items": [],
        "estimated_items": [],
        "adjustments": [],
    }

    result = calculate_risk_adjusted_true_cost(price)

    assert result["probability_analysis"]["available"] is False
    assert result["probability_analysis"]["p50"] is None
    assert result["probability_analysis"]["p90"] is None


def test_invalid_price_range_is_rejected():
    price = {
        "leveled_low": Decimal("120000"),
        "leveled_base": Decimal("110000"),
        "leveled_high": Decimal("130000"),
        "unresolved_items": [],
        "estimated_items": [],
        "adjustments": [],
    }

    with pytest.raises(RiskAdjustedCostError):
        calculate_risk_adjusted_true_cost(price)

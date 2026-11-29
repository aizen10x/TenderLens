
import pytest
from decimal import Decimal

from backend.app.core.scope_analysis import analyze_vendor_scope
from backend.app.core.validation import (
    validate_quotation_item,
    ValidationError,
)


def test_missing_boq_item_is_not_mentioned():
    boq = [
        {"item": "Cement", "quantity": 200, "unit": "Bags"}
    ]

    quotation = []

    result = analyze_vendor_scope(boq, quotation)

    assert result["items"][0]["status"] == "NOT_MENTIONED"


def test_quantity_mismatch_is_partially_included():
    boq = [
        {"item": "Cement", "quantity": 200, "unit": "Bags"}
    ]

    quotation = [
        {
            "item": "Cement",
            "quantity": 150,
            "unit": "Bags",
            "status": "included",
        }
    ]

    result = analyze_vendor_scope(boq, quotation)

    assert result["items"][0]["status"] == "PARTIALLY_INCLUDED"
    assert result["items"][0]["boq_quantity"] == Decimal("200")
    assert result["items"][0]["vendor_quantity"] == Decimal("150")


def test_incompatible_units_are_ambiguous():
    boq = [
        {"item": "Cement", "quantity": 200, "unit": "Bags"}
    ]

    quotation = [
        {
            "item": "Cement",
            "quantity": 1000,
            "unit": "KG",
            "status": "included",
        }
    ]

    result = analyze_vendor_scope(boq, quotation)

    assert result["items"][0]["status"] == "AMBIGUOUS_MAPPING"
    assert "could not be compared" in result["items"][0]["issue"]


def test_duplicate_quotation_rows_are_ambiguous():
    boq = [
        {"item": "Cement", "quantity": 200, "unit": "Bags"}
    ]

    quotation = [
        {
            "item": "Cement",
            "quantity": 200,
            "unit": "Bags",
            "status": "included",
        },
        {
            "item": "Cement",
            "quantity": 200,
            "unit": "Bags",
            "status": "included",
        },
    ]

    result = analyze_vendor_scope(boq, quotation)

    assert result["items"][0]["status"] == "AMBIGUOUS_MAPPING"
    assert "Multiple quotation rows" in result["items"][0]["issue"]


def test_unmatched_quotation_item_is_ambiguous():
    boq = [
        {"item": "Cement", "quantity": 200, "unit": "Bags"}
    ]

    quotation = [
        {
            "item": "Unknown Material",
            "quantity": 10,
            "unit": "KG",
            "status": "included",
        }
    ]

    result = analyze_vendor_scope(boq, quotation)

    assert result["items"][0]["status"] == "NOT_MENTIONED"
    assert result["items"][1]["status"] == "AMBIGUOUS_MAPPING"


def test_invalid_quotation_total_raises_validation_error():
    quotation_item = {
        "item": "Cement",
        "quantity": 200,
        "rate": 380,
        "total": 70000,
        "status": "included",
    }

    with pytest.raises(ValidationError, match="Total mismatch"):
        validate_quotation_item(quotation_item)


def test_explicitly_excluded_item_needs_no_financial_values():
    quotation_item = {
        "item": "Scaffolding",
        "quantity": None,
        "rate": None,
        "total": None,
        "status": "excluded",
    }

    result = validate_quotation_item(quotation_item)

    assert result["valid"] is True
    assert result["status"] == "EXPLICITLY_EXCLUDED"


def test_negative_rate_is_rejected():
    quotation_item = {
        "item": "Cement",
        "quantity": 200,
        "rate": -10,
        "total": -2000,
        "status": "included",
    }

    with pytest.raises(ValidationError, match="Rate cannot be negative"):
        validate_quotation_item(quotation_item)

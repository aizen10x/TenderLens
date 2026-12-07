
from pathlib import Path
from decimal import Decimal

import pytest

from backend.app.core.pipeline import run_usp1


PROJECT_ROOT = Path(__file__).resolve().parents[1]
GOLDEN_DIR = PROJECT_ROOT / "data" / "golden"


def run_golden_pipeline():
    return run_usp1(
        GOLDEN_DIR / "boq.csv",
        {
            "Vendor A": GOLDEN_DIR / "vendor_a.csv",
            "Vendor B": GOLDEN_DIR / "vendor_b.csv",
            "Vendor C": GOLDEN_DIR / "vendor_c.csv",
        },
    )


def test_pipeline_returns_usp1_and_usp2_results():
    result = run_golden_pipeline()

    assert result["vendor_count"] == 3

    for vendor in result["vendors"].values():
        assert "scope_analysis" in vendor
        assert "leveled_price" in vendor
        assert "specification_analysis" in vendor


def test_all_vendor_specification_eligibility():
    result = run_golden_pipeline()
    vendors = result["vendors"]

    assert (
        vendors["Vendor A"]["specification_analysis"]["eligibility"]
        == "COMPLIANT"
    )

    assert (
        vendors["Vendor B"]["specification_analysis"]["eligibility"]
        == "NON_COMPLIANT_MANDATORY"
    )

    assert (
        vendors["Vendor C"]["specification_analysis"]["eligibility"]
        == "COMPLIANT"
    )


def test_vendor_b_leveled_price_range():
    result = run_golden_pipeline()
    price = result["vendors"]["Vendor B"]["leveled_price"]

    assert price["leveled_low"] == Decimal("1139000")
    assert price["leveled_base"] == Decimal("1141500")
    assert price["leveled_high"] == Decimal("1144000")
    assert price["is_partial"] is True


def test_vendor_b_specification_findings():
    result = run_golden_pipeline()
    analysis = result["vendors"]["Vendor B"]["specification_analysis"]

    concrete = next(
        item for item in analysis["items"]
        if item["item"] == "Ready Mix Concrete"
    )

    steel = next(
        item for item in analysis["items"]
        if item["item"] == "TMT Steel"
    )

    assert concrete["classification"] == "DOWNGRADE"
    assert steel["classification"] == "MISSING_INFORMATION"


def test_pipeline_includes_risk_adjusted_true_cost():
    result = run_golden_pipeline()

    for vendor in result["vendors"].values():
        assert "risk_adjusted_true_cost" in vendor

    vendor_b = result["vendors"]["Vendor B"]["risk_adjusted_true_cost"]

    assert vendor_b["cost_status"] == "PARTIAL_ESTIMATED"
    assert vendor_b["risk_adjusted_true_cost"]["base"] == Decimal("1141500")


def test_pipeline_recommendation_selects_vendor_c():
    result = run_golden_pipeline()

    recommendation = result["recommendation"]

    assert recommendation["primary_pick"]["vendor"] == "Vendor C"
    assert recommendation["alternates"][0]["vendor"] == "Vendor A"
    assert recommendation["not_recommended"][0]["vendor"] == "Vendor B"
    assert recommendation["close_call"] is True


def test_pipeline_includes_fix_to_win_results():
    result = run_golden_pipeline()

    assert result["fix_to_win"]["status"] == "SUCCESS"

    vendors = result["fix_to_win"]["vendors"]

    assert vendors["Vendor A"]["contender_status"] == "PRICE_CUT_REQUIRED"
    assert vendors["Vendor B"]["contender_status"] == "POSSIBLE_CONTENDER"
    assert vendors["Vendor C"]["contender_status"] == "PRIMARY_PICK"


def test_fix_to_win_golden_calculations():
    result = run_golden_pipeline()
    vendor_b = result["fix_to_win"]["vendors"]["Vendor B"]

    assert vendor_b["break_even_budget"]["low"] == Decimal("56000")
    assert vendor_b["break_even_budget"]["base"] == Decimal("58500")
    assert vendor_b["break_even_budget"]["high"] == Decimal("61000")

    assert vendor_b["estimated_fix_cost"]["low"] == Decimal("25000")
    assert vendor_b["estimated_fix_cost"]["base"] == Decimal("27500")
    assert vendor_b["estimated_fix_cost"]["high"] == Decimal("30000")


def test_fix_to_win_never_changes_original_recommendation():
    result = run_golden_pipeline()

    assert result["recommendation"]["primary_pick"]["vendor"] == "Vendor C"

    assert (
        result["vendors"]["Vendor B"]["specification_analysis"]["eligibility"]
        == "NON_COMPLIANT_MANDATORY"
    )

    assert (
        result["fix_to_win"]["vendors"]["Vendor B"]["current_decision_unchanged"]
        is True
    )


def test_pipeline_rejects_empty_vendor_list():
    with pytest.raises(ValueError, match="At least one vendor quotation"):
        run_usp1(
            GOLDEN_DIR / "boq.csv",
            {},
        )

from backend.app.core.ingest import load_tabular_file
from backend.app.core.pipeline import run_usp1_from_data


def test_uploaded_specification_requirement_overrides_boq_requirement():
    boq_items = load_tabular_file(GOLDEN_DIR / "boq.csv")
    vendor_b = load_tabular_file(GOLDEN_DIR / "vendor_b.csv")

    original_concrete_spec = next(
        item["required_spec"]
        for item in boq_items
        if item["item"] == "Ready Mix Concrete"
    )

    result = run_usp1_from_data(
        boq_items=boq_items,
        vendor_data={"Vendor B": vendor_b},
        specification_requirements={
            "Ready Mix Concrete": {
                "required_spec": "M20",
                "page": 1,
                "source_text": "Ready Mix Concrete: M20",
            }
        },
    )

    analysis = result["vendors"]["Vendor B"]["specification_analysis"]

    concrete = next(
        item for item in analysis["items"]
        if item["item"] == "Ready Mix Concrete"
    )

    assert original_concrete_spec == "M25"
    assert concrete["required_spec"] == "M20"
    assert concrete["classification"] == "COMPLIANT"

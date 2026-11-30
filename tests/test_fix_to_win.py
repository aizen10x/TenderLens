
from decimal import Decimal

from backend.app.core.fix_to_win import analyze_fix_to_win
from backend.app.core.ingest import load_tabular_file
from backend.app.core.pipeline import run_usp1


BOQ_FILE = "data/golden/boq.csv"

VENDOR_FILES = {
    "Vendor A": "data/golden/vendor_a.csv",
    "Vendor B": "data/golden/vendor_b.csv",
    "Vendor C": "data/golden/vendor_c.csv",
}


def run_golden_fix_to_win():
    pipeline_result = run_usp1(BOQ_FILE, VENDOR_FILES)

    boq_items = load_tabular_file(BOQ_FILE)

    vendor_rows = {
        name: load_tabular_file(path)
        for name, path in VENDOR_FILES.items()
    }

    result = analyze_fix_to_win(
        boq_items=boq_items,
        vendors=pipeline_result["vendors"],
        vendor_rows=vendor_rows,
        recommendation=pipeline_result["recommendation"],
    )

    return result, pipeline_result


def test_golden_vendor_b_break_even_budget():
    result, _ = run_golden_fix_to_win()

    vendor_b = result["vendors"]["Vendor B"]

    assert vendor_b["break_even_budget"]["low"] == Decimal("56000")
    assert vendor_b["break_even_budget"]["base"] == Decimal("58500")
    assert vendor_b["break_even_budget"]["high"] == Decimal("61000")


def test_golden_vendor_b_concrete_fix_estimate():
    result, _ = run_golden_fix_to_win()

    vendor_b = result["vendors"]["Vendor B"]

    concrete = next(
        fix for fix in vendor_b["fix_estimates"]
        if fix["item"] == "Ready Mix Concrete"
    )

    assert concrete["status"] == "ESTIMATED"
    assert concrete["low"] == Decimal("25000")
    assert concrete["base"] == Decimal("27500")
    assert concrete["high"] == Decimal("30000")
    assert concrete["source"] == "Estimated from other vendors"


def test_golden_vendor_b_steel_cost_remains_unresolved():
    result, _ = run_golden_fix_to_win()

    vendor_b = result["vendors"]["Vendor B"]

    steel = next(
        item for item in vendor_b["unresolved_items"]
        if item["item"] == "TMT Steel"
    )

    assert steel["reason"] is not None

    assert not any(
        fix["item"] == "TMT Steel"
        and fix["status"] == "ESTIMATED"
        for fix in vendor_b["fix_estimates"]
    )


def test_golden_vendor_b_is_possible_contender():
    result, _ = run_golden_fix_to_win()

    vendor_b = result["vendors"]["Vendor B"]

    assert vendor_b["contender_status"] == "POSSIBLE_CONTENDER"


def test_golden_scaffolding_is_not_double_counted():
    result, _ = run_golden_fix_to_win()

    vendor_b = result["vendors"]["Vendor B"]

    scaffolding = next(
        blocker for blocker in vendor_b["blockers"]
        if blocker["item"] == "Scaffolding"
    )

    assert "Not double-counted" in scaffolding["cost_treatment"]

    assert not any(
        fix["item"] == "Scaffolding"
        for fix in vendor_b["fix_estimates"]
    )


def test_golden_vendor_a_price_cut_target():
    result, _ = run_golden_fix_to_win()

    vendor_a = result["vendors"]["Vendor A"]

    assert (
        vendor_a["price_cut_target"]["must_be_more_than"]
        == Decimal("1000")
    )


def test_fix_to_win_does_not_change_recommendation():
    result, pipeline_result = run_golden_fix_to_win()

    assert (
        pipeline_result["recommendation"]["primary_pick"]["vendor"]
        == "Vendor C"
    )

    assert (
        pipeline_result["vendors"]["Vendor B"]
        ["specification_analysis"]["eligibility"]
        == "NON_COMPLIANT_MANDATORY"
    )

    assert (
        result["vendors"]["Vendor B"]["current_decision_unchanged"]
        is True
    )


def test_fix_to_win_reports_no_primary_pick():
    result = analyze_fix_to_win(
        boq_items=[],
        vendors={"Vendor A": {}},
        vendor_rows={"Vendor A": []},
        recommendation={"primary_pick": None},
    )

    assert result["status"] == "NO_PRIMARY_PICK"

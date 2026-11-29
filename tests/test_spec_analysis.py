
from pathlib import Path

from backend.app.core.ingest import load_tabular_file
from backend.app.core.spec_analysis import (
    compare_specification,
    analyze_vendor_specifications,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
GOLDEN_DIR = PROJECT_ROOT / "data" / "golden"


def load_golden_data():
    boq = load_tabular_file(GOLDEN_DIR / "boq.csv")

    vendor_a = load_tabular_file(GOLDEN_DIR / "vendor_a.csv")
    vendor_b = load_tabular_file(GOLDEN_DIR / "vendor_b.csv")
    vendor_c = load_tabular_file(GOLDEN_DIR / "vendor_c.csv")

    return boq, vendor_a, vendor_b, vendor_c


def test_exact_specification_match():
    result = compare_specification("M25", "M25")

    assert result["classification"] == "COMPLIANT"


def test_concrete_downgrade():
    result = compare_specification("M25", "M20")

    assert result["classification"] == "DOWNGRADE"


def test_missing_specification():
    result = compare_specification("Fe500D", "")

    assert result["classification"] == "MISSING_INFORMATION"


def test_higher_concrete_grade_requires_confirmation():
    result = compare_specification("M25", "M30")

    assert result["classification"] == "CLARIFICATION_REQUIRED"


def test_thickness_downgrade():
    result = compare_specification("18mm plywood", "12mm plywood")

    assert result["classification"] == "DOWNGRADE"


def test_vendor_a_is_compliant():
    boq, vendor_a, _, _ = load_golden_data()

    result = analyze_vendor_specifications(boq, vendor_a)

    assert result["eligibility"] == "COMPLIANT"


def test_vendor_b_is_mandatory_non_compliant():
    boq, _, vendor_b, _ = load_golden_data()

    result = analyze_vendor_specifications(boq, vendor_b)

    assert result["eligibility"] == "NON_COMPLIANT_MANDATORY"

    concrete = next(
        item for item in result["items"]
        if item["item"] == "Ready Mix Concrete"
    )

    steel = next(
        item for item in result["items"]
        if item["item"] == "TMT Steel"
    )

    assert concrete["classification"] == "DOWNGRADE"
    assert steel["classification"] == "MISSING_INFORMATION"


def test_vendor_c_is_compliant():
    boq, _, _, vendor_c = load_golden_data()

    result = analyze_vendor_specifications(boq, vendor_c)

    assert result["eligibility"] == "COMPLIANT"


def test_mandatory_downgrade_overrides_other_compliant_items():
    boq, _, vendor_b, _ = load_golden_data()

    result = analyze_vendor_specifications(boq, vendor_b)

    assert result["eligibility"] == "NON_COMPLIANT_MANDATORY"

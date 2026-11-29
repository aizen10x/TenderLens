
from pathlib import Path
from decimal import Decimal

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

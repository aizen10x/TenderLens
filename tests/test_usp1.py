
from pathlib import Path
from decimal import Decimal

from backend.app.core.pipeline import run_usp1


# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parents[1]
GOLDEN_DIR = PROJECT_ROOT / "data" / "golden"


# Golden dataset files
BOQ_FILE = GOLDEN_DIR / "boq.csv"

VENDOR_FILES = {
    "Vendor A": str(GOLDEN_DIR / "vendor_a.csv"),
    "Vendor B": str(GOLDEN_DIR / "vendor_b.csv"),
    "Vendor C": str(GOLDEN_DIR / "vendor_c.csv"),
}


def get_results():
    """Run USP1 pipeline using the golden dataset."""
    return run_usp1(
        boq_file=str(BOQ_FILE),
        vendor_files=VENDOR_FILES
    )


def test_golden_dataset_has_three_vendors():
    result = get_results()

    assert result["vendor_count"] == 3
    assert set(result["vendors"].keys()) == {
        "Vendor A",
        "Vendor B",
        "Vendor C",
    }


def test_quoted_totals_match_expected_results():
    result = get_results()
    vendors = result["vendors"]

    assert vendors["Vendor A"]["quoted_total"] == Decimal("1201000")
    assert vendors["Vendor B"]["quoted_total"] == Decimal("1059000")
    assert vendors["Vendor C"]["quoted_total"] == Decimal("1200000")


def test_vendor_a_leveled_price_is_complete():
    result = get_results()
    price = result["vendors"]["Vendor A"]["leveled_price"]

    assert price["leveled_low"] == Decimal("1201000")
    assert price["leveled_base"] == Decimal("1201000")
    assert price["leveled_high"] == Decimal("1201000")
    assert price["is_partial"] is False
    assert price["price_status"] == "COMPLETE"


def test_vendor_b_leveled_price_includes_scaffolding_estimate():
    result = get_results()
    price = result["vendors"]["Vendor B"]["leveled_price"]

    assert price["leveled_low"] == Decimal("1139000")
    assert price["leveled_base"] == Decimal("1141500")
    assert price["leveled_high"] == Decimal("1144000")

    assert price["is_partial"] is True
    assert price["price_status"] == "PARTIAL_ESTIMATED"

    assert "Scaffolding" in price["estimated_items"]


def test_vendor_b_scaffolding_is_explicitly_excluded():
    result = get_results()

    items = result["vendors"]["Vendor B"]["scope_analysis"]["items"]

    scaffolding = next(
        item for item in items
        if item["item"] == "Scaffolding"
    )

    assert scaffolding["status"] == "EXPLICITLY_EXCLUDED"


def test_vendor_a_and_c_have_no_validation_errors():
    result = get_results()
    vendors = result["vendors"]

    assert vendors["Vendor A"]["validation_errors"] == []
    assert vendors["Vendor C"]["validation_errors"] == []

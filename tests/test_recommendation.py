
from decimal import Decimal

from backend.app.core.recommendation import recommend_vendor


def make_vendor(
    eligibility,
    base,
    low=None,
    high=None,
    is_partial=False,
    price_status="COMPLETE",
):
    return {
        "specification_analysis": {
            "eligibility": eligibility,
        },
        "scope_analysis": {
            "items": [],
        },
        "leveled_price": {
            "leveled_base": Decimal(str(base)),
            "leveled_low": Decimal(str(low if low is not None else base)),
            "leveled_high": Decimal(str(high if high is not None else base)),
            "is_partial": is_partial,
            "price_status": price_status,
        },
    }


def test_golden_dataset_recommends_vendor_c():
    vendors = {
        "Vendor A": make_vendor("COMPLIANT", 1201000),
        "Vendor B": make_vendor("NON_COMPLIANT_MANDATORY", 1141500),
        "Vendor C": make_vendor("COMPLIANT", 1200000),
    }

    result = recommend_vendor(vendors)

    assert result["status"] == "SUCCESS"
    assert result["primary_pick"]["vendor"] == "Vendor C"
    assert result["primary_pick"]["decision"] == "PRIMARY_PICK"
    assert result["alternates"][0]["vendor"] == "Vendor A"
    assert result["alternates"][0]["decision"] == "COMPLIANT_ALTERNATE"
    assert result["not_recommended"][0]["vendor"] == "Vendor B"
    assert result["not_recommended"][0]["decision"] == "NOT_RECOMMENDED"


def test_golden_dataset_detects_close_call():
    vendors = {
        "Vendor A": make_vendor("COMPLIANT", 1201000),
        "Vendor C": make_vendor("COMPLIANT", 1200000),
    }

    result = recommend_vendor(vendors)

    assert result["close_call"] is True
    assert result["lead_margin"] == Decimal("1000")
    assert result["lead_margin_percent"] < Decimal("1")


def test_partial_primary_price_requires_clarification():
    vendors = {
        "Vendor A": make_vendor(
            "COMPLIANT",
            1200000,
            low=1190000,
            high=1210000,
            is_partial=True,
            price_status="PARTIAL_ESTIMATED",
        )
    }

    result = recommend_vendor(vendors)

    assert result["primary_pick"]["vendor"] == "Vendor A"
    assert result["recommendation_status"] == "RECOMMENDED_SUBJECT_TO_CLARIFICATION"


def test_no_compliant_vendor_means_no_recommendation():
    vendors = {
        "Vendor B": make_vendor("NON_COMPLIANT_MANDATORY", 1059000),
        "Vendor D": make_vendor("INSUFFICIENT_INFORMATION", 1100000),
    }

    result = recommend_vendor(vendors)

    assert result["status"] == "NO_RECOMMENDATION"
    assert result["primary_pick"] is None


def test_cheaper_insufficient_vendor_requires_clarification():
    vendors = {
        "Vendor A": make_vendor("COMPLIANT", 1200000),
        "Vendor B": make_vendor(
            "INSUFFICIENT_INFORMATION",
            1100000,
            is_partial=True,
            price_status="PARTIAL_LOWER_BOUND",
        ),
    }

    result = recommend_vendor(vendors)

    assert result["primary_pick"]["vendor"] == "Vendor A"
    assert result["recommendation_status"] == "RECOMMENDED_SUBJECT_TO_CLARIFICATION"
    assert any(
    item["vendor"] == "Vendor B"
    for item in result["insufficient_information"]
)
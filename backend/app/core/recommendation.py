
from decimal import Decimal, InvalidOperation
from typing import Any


class RecommendationError(Exception):
    """Raised when vendor recommendation cannot be evaluated safely."""


def _to_decimal(value: Any, field_name: str) -> Decimal:
    """Convert a value to a finite Decimal safely."""

    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise RecommendationError(
            f"{field_name} must be a valid number."
        )

    if not number.is_finite():
        raise RecommendationError(
            f"{field_name} must be finite."
        )

    return number


def _get_price(vendor: dict[str, Any]) -> dict[str, Any]:
    """Read Leveled Price without treating missing values as zero."""

    price = vendor.get("leveled_price")

    if not isinstance(price, dict):
        return {
            "base": None,
            "low": None,
            "high": None,
            "is_partial": True,
            "price_status": "UNAVAILABLE",
        }

    base = price.get("leveled_base")
    low = price.get("leveled_low")
    high = price.get("leveled_high")

    if base is None or low is None or high is None:
        return {
            "base": None,
            "low": None,
            "high": None,
            "is_partial": True,
            "price_status": price.get(
                "price_status", "UNAVAILABLE"
            ),
        }

    return {
        "base": _to_decimal(base, "Leveled base price"),
        "low": _to_decimal(low, "Leveled low price"),
        "high": _to_decimal(high, "Leveled high price"),
        "is_partial": bool(price.get("is_partial", False)),
        "price_status": price.get("price_status", "UNKNOWN"),
    }


def _get_eligibility(vendor: dict[str, Any]) -> str:
    specification = vendor.get("specification_analysis") or {}
    return str(
        specification.get("eligibility", "INSUFFICIENT_INFORMATION")
    ).upper()


def _get_scope_issues(vendor: dict[str, Any]) -> list[dict[str, Any]]:
    scope = vendor.get("scope_analysis") or {}
    issues = []

    blocking_statuses = {
        "EXPLICITLY_EXCLUDED",
        "NOT_MENTIONED",
        "PARTIALLY_INCLUDED",
        "AMBIGUOUS_MAPPING",
    }

    for item in scope.get("items", []):
        status = str(item.get("status", "")).upper()

        if status in blocking_statuses:
            issues.append({
                "item": item.get("item"),
                "status": status,
                "issue": item.get("issue"),
            })

    return issues


def recommend_vendor(vendors: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """
    Generate an explainable vendor recommendation.

    Rules:
    - Only COMPLIANT vendors are recommendation candidates.
    - Lowest Leveled base price wins.
    - Other compliant vendors become COMPLIANT_ALTERNATE.
    - Mandatory failures are NOT_RECOMMENDED.
    - Partial primary pricing or a potentially cheaper
      insufficient-information vendor requires clarification.
    - Never treat an unknown price as zero.
    """

    if not vendors:
        raise RecommendationError("No vendor results were provided.")

    eligible = []
    insufficient = []
    not_recommended = []

    for vendor_name, vendor_data in vendors.items():
        eligibility = _get_eligibility(vendor_data)
        price = _get_price(vendor_data)

        record = {
            "vendor": vendor_name,
            "eligibility": eligibility,
            "price": price,
            "scope_issues": _get_scope_issues(vendor_data),
        }

        if eligibility == "COMPLIANT":
            if price["base"] is not None:
                eligible.append(record)
            else:
                insufficient.append(record)
        elif eligibility == "INSUFFICIENT_INFORMATION":
            insufficient.append(record)
        else:
            not_recommended.append(record)

    if not eligible:
        return {
            "status": "NO_RECOMMENDATION",
            "recommendation_status": "No vendor can currently be recommended.",
            "primary_pick": None,
            "alternates": [],
            "not_recommended": [
                {
                    "vendor": item["vendor"],
                    "eligibility": item["eligibility"],
                    "reason": "Vendor does not meet the recommendation eligibility requirements.",
                }
                for item in not_recommended
            ],
            "insufficient_information": [
                {
                    "vendor": item["vendor"],
                    "reason": "Eligibility or pricing information is incomplete.",
                }
                for item in insufficient
            ],
            "explanation": "No vendor has both COMPLIANT eligibility and a usable Leveled base price.",
        }

    eligible.sort(key=lambda item: item["price"]["base"])

    primary = eligible[0]
    alternates = eligible[1:]

    primary_base = primary["price"]["base"]
    primary_partial = primary["price"]["is_partial"]

    # Check whether an insufficient-information vendor could
    # potentially be cheaper than the primary pick.
    potentially_cheaper = []

    for item in insufficient:
        low = item["price"]["low"]
        base = item["price"]["base"]

        comparison_price = low if low is not None else base

        if comparison_price is None or comparison_price < primary_base:
            potentially_cheaper.append(item["vendor"])

    clarification_required = (
        primary_partial or bool(potentially_cheaper)
    )

    recommendation_status = (
        "RECOMMENDED_SUBJECT_TO_CLARIFICATION"
        if clarification_required
        else "RECOMMENDED"
    )

    # Lead margin against the closest compliant challenger.
    lead_margin = None
    lead_margin_percent = None
    close_call = False

    if alternates:
        challenger_base = alternates[0]["price"]["base"]
        lead_margin = challenger_base - primary_base

        if primary_base > 0:
            lead_margin_percent = (
                lead_margin / primary_base
            ) * Decimal("100")

            close_call = lead_margin_percent < Decimal("1")

    primary_result = {
        "vendor": primary["vendor"],
        "decision": "PRIMARY_PICK",
        "leveled_base": primary_base,
        "leveled_low": primary["price"]["low"],
        "leveled_high": primary["price"]["high"],
        "price_status": primary["price"]["price_status"],
        "is_partial": primary_partial,
        "scope_issues": primary["scope_issues"],
        "reason": (
            "Lowest Leveled base price among vendors with COMPLIANT technical eligibility."
        ),
    }

    alternate_results = []

    for item in alternates:
        gap = item["price"]["base"] - primary_base

        alternate_results.append({
            "vendor": item["vendor"],
            "decision": "COMPLIANT_ALTERNATE",
            "leveled_base": item["price"]["base"],
            "price_gap": gap,
            "scope_issues": item["scope_issues"],
            "reason": (
                "Technically compliant, but has a higher Leveled base price than the primary pick."
            ),
        })

    rejected_results = []

    for item in not_recommended:
        rejected_results.append({
            "vendor": item["vendor"],
            "decision": "NOT_RECOMMENDED",
            "eligibility": item["eligibility"],
            "reason": (
                "Does not meet the technical eligibility requirements."
            ),
        })

    return {
        "status": "SUCCESS",
        "recommendation_status": recommendation_status,
        "primary_pick": primary_result,
        "alternates": alternate_results,
        "not_recommended": rejected_results,
        "insufficient_information": [
            {
                "vendor": name,
                "reason": "Clarification is required before this vendor can be considered."
            }
            for name in potentially_cheaper
        ],
        "lead_margin": lead_margin,
        "lead_margin_percent": lead_margin_percent,
        "close_call": close_call,
        "explanation": (
            "Recommendation is based on technical eligibility and Leveled base price. "
            "The final award decision remains with the buyer."
        ),
    }

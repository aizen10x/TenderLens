
from decimal import Decimal, InvalidOperation
from typing import Any
import re
import math


class SpecificationAnalysisError(Exception):
    """Raised when specification analysis cannot be completed safely."""


# --------------------------------------------------
# BASIC NORMALIZATION
# --------------------------------------------------

def normalize_spec(value: Any) -> str:
    """Normalize specification text and handle empty CSV values."""

    if value is None:
        return ""

    # Handle floating-point NaN values from CSV/Excel loaders.
    if isinstance(value, float) and math.isnan(value):
        return ""

    # Handle Decimal NaN values.
    if isinstance(value, Decimal) and value.is_nan():
        return ""

    cleaned = re.sub(
        r"\s+",
        " ",
        str(value).strip().casefold()
    )

    # Treat common empty-value representations as missing.
    if cleaned in {"", "nan", "none", "null", "nat", "<na>"}:
        return ""

    return cleaned


def _item_key(value: Any) -> str:
    return normalize_spec(value)


# --------------------------------------------------
# SPECIFICATION ATTRIBUTE EXTRACTION
# --------------------------------------------------

def _extract_grade(value: str, prefix: str) -> Decimal | None:
    """
    Extract a numeric grade.

    Examples:
    M25 -> 25
    Fe500D -> 500
    """

    pattern = rf"\b{re.escape(prefix)}\s*(\d+(?:\.\d+)?)"

    match = re.search(pattern, value, re.IGNORECASE)

    if not match:
        return None

    try:
        return Decimal(match.group(1))
    except InvalidOperation:
        return None


def _extract_thickness(value: str) -> Decimal | None:
    """Extract thickness expressed in mm."""

    match = re.search(
        r"(\d+(?:\.\d+)?)\s*mm\b",
        value,
        re.IGNORECASE,
    )

    if not match:
        return None

    try:
        return Decimal(match.group(1))
    except InvalidOperation:
        return None


# --------------------------------------------------
# SPECIFICATION COMPARISON
# --------------------------------------------------

def compare_specification(
    required_spec: Any,
    offered_spec: Any,
) -> dict[str, Any]:
    """
    Compare one required specification with one
    vendor-offered specification.

    The engine does not claim engineering certification.
    Uncertain comparisons require human clarification.
    """

    required = normalize_spec(required_spec)
    offered = normalize_spec(offered_spec)

    if not required:
        return {
            "classification": "NOT_COMPARABLE",
            "required_spec": required_spec,
            "offered_spec": offered_spec,
            "reason": "No required specification is available.",
        }

    if not offered:
        return {
            "classification": "MISSING_INFORMATION",
            "required_spec": required_spec,
            "offered_spec": offered_spec,
            "reason": "Vendor has not stated the offered specification.",
        }

    # Exact normalized match
    if required == offered:
        return {
            "classification": "COMPLIANT",
            "required_spec": required_spec,
            "offered_spec": offered_spec,
            "reason": "Offered specification matches the requirement.",
        }

    # Concrete grade comparison: M25 vs M20
    required_m = _extract_grade(required, "m")
    offered_m = _extract_grade(offered, "m")

    if required_m is not None and offered_m is not None:

        if offered_m < required_m:
            classification = "DOWNGRADE"
            reason = (
                f"Offered concrete grade M{offered_m} "
                f"is lower than required M{required_m}."
            )

        elif offered_m > required_m:
            classification = "CLARIFICATION_REQUIRED"
            reason = (
                f"Offered concrete grade M{offered_m} is higher "
                f"than required M{required_m}. User confirmation "
                "is required; higher grade is not auto-accepted."
            )

        else:
            classification = "DIFFERENT_SPEC"
            reason = (
                "Concrete grade number matches, but the "
                "complete specification differs."
            )

        return {
            "classification": classification,
            "required_spec": required_spec,
            "offered_spec": offered_spec,
            "reason": reason,
        }

    # Steel grade comparison: Fe500 vs Fe550
    required_fe = _extract_grade(required, "fe")
    offered_fe = _extract_grade(offered, "fe")

    if required_fe is not None and offered_fe is not None:

        if offered_fe < required_fe:
            classification = "DOWNGRADE"
            reason = (
                f"Offered steel grade Fe{offered_fe} "
                f"is lower than required Fe{required_fe}."
            )

        elif offered_fe > required_fe:
            classification = "CLARIFICATION_REQUIRED"
            reason = (
                "Offered steel grade is numerically higher. "
                "User confirmation is required."
            )

        else:
            classification = "CLARIFICATION_REQUIRED"
            reason = (
                "Steel grade number matches, but additional "
                "grade suffix or specification details differ."
            )

        return {
            "classification": classification,
            "required_spec": required_spec,
            "offered_spec": offered_spec,
            "reason": reason,
        }

    # Thickness comparison: 18mm vs 12mm
    required_thickness = _extract_thickness(required)
    offered_thickness = _extract_thickness(offered)

    if (
        required_thickness is not None
        and offered_thickness is not None
    ):

        if offered_thickness < required_thickness:
            classification = "DOWNGRADE"
            reason = (
                f"Offered thickness {offered_thickness}mm "
                f"is lower than required {required_thickness}mm."
            )

        elif offered_thickness > required_thickness:
            classification = "CLARIFICATION_REQUIRED"
            reason = (
                "Offered thickness is higher than required. "
                "User confirmation is needed."
            )

        else:
            classification = "DIFFERENT_SPEC"
            reason = "Other specification attributes differ."

        return {
            "classification": classification,
            "required_spec": required_spec,
            "offered_spec": offered_spec,
            "reason": reason,
        }

    # Unknown or non-comparable specification difference.
    return {
        "classification": "DIFFERENT_SPEC",
        "required_spec": required_spec,
        "offered_spec": offered_spec,
        "reason": (
            "Offered specification differs from the requirement. "
            "Technical review is required."
        ),
    }


# --------------------------------------------------
# VENDOR-LEVEL SPECIFICATION ANALYSIS
# --------------------------------------------------

def analyze_vendor_specifications(
    boq_items: list[dict[str, Any]],
    quotation_items: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Compare required BOQ specifications with vendor offers.

    Only exact item-name matching is used here.
    Ambiguous or duplicate item mappings are not guessed.
    """

    quotation_lookup: dict[str, list[dict[str, Any]]] = {}

    for quote in quotation_items:
        key = _item_key(quote.get("item"))

        if not key:
            continue

        quotation_lookup.setdefault(key, []).append(quote)

    results = []

    for boq_item in boq_items:

        required_spec = boq_item.get("required_spec")

        # Items without a required specification are not
        # part of this technical comparison.
        if not normalize_spec(required_spec):
            continue

        item_name = boq_item.get("item")
        key = _item_key(item_name)

        mandatory_value = str(
            boq_item.get("mandatory", "")
        ).strip().casefold()

        mandatory = mandatory_value in {
            "yes", "true", "1", "mandatory"
        }

        matches = quotation_lookup.get(key, [])

        if len(matches) == 0:
            comparison = {
                "classification": "NOT_COMPARABLE",
                "required_spec": required_spec,
                "offered_spec": None,
                "reason": (
                    "No matching quotation item was found. "
                    "Vendor offer cannot be technically compared."
                ),
            }
            source = None

        elif len(matches) > 1:
            comparison = {
                "classification": "NOT_COMPARABLE",
                "required_spec": required_spec,
                "offered_spec": None,
                "reason": (
                    "Multiple quotation rows match this BOQ item. "
                    "Human review is required."
                ),
            }
            source = None

        else:
            quote = matches[0]

            source = {
                "file": quote.get("_source_file"),
                "row": quote.get("_source_row"),
            }

            quote_status = str(
                quote.get("status", "")
            ).strip().casefold()

            if quote_status in {"excluded", "exclude", "no"}:
                comparison = {
                    "classification": "NOT_COMPARABLE",
                    "required_spec": required_spec,
                    "offered_spec": quote.get("offered_spec"),
                    "reason": (
                        "Vendor explicitly excluded this item. "
                        "Technical compliance cannot be established."
                    ),
                }

            elif quote_status in {
                "partial", "partially included", "alternate", "optional"
            }:
                comparison = {
                    "classification": "CLARIFICATION_REQUIRED",
                    "required_spec": required_spec,
                    "offered_spec": quote.get("offered_spec"),
                    "reason": (
                        "Item is partially included or offered as "
                        "an alternate. Clarification is required."
                    ),
                }

            else:
                comparison = compare_specification(
                    required_spec,
                    quote.get("offered_spec"),
                )

        results.append({
            "item": item_name,
            "mandatory": mandatory,
            **comparison,
            "source": source,
        })

    # --------------------------------------------------
    # MANDATORY ELIGIBILITY RULES
    # --------------------------------------------------

    mandatory_classifications = {
        item["classification"]
        for item in results
        if item["mandatory"]
    }

    if "DOWNGRADE" in mandatory_classifications:
        eligibility = "NON_COMPLIANT_MANDATORY"

    elif mandatory_classifications.intersection({
        "DIFFERENT_SPEC",
        "MISSING_INFORMATION",
        "CLARIFICATION_REQUIRED",
        "NOT_COMPARABLE",
    }):
        eligibility = "INSUFFICIENT_INFORMATION"

    else:
        eligibility = "COMPLIANT"

    counts = {}

    for item in results:
        classification = item["classification"]

        counts[classification] = (
            counts.get(classification, 0) + 1
        )

    return {
        "eligibility": eligibility,
        "total_items_analyzed": len(results),
        "classification_counts": counts,
        "items": results,
    }


from decimal import Decimal, InvalidOperation
from typing import Any

from backend.app.core.units import (
    normalize_unit,
    convert_quantity,
    UnitConversionError,
)


def normalize_status(status: Any) -> str:
    """Normalize vendor inclusion status without assuming blank means included."""

    value = str(status or "").strip().lower()

    if value in {"included", "include", "yes"}:
        return "INCLUDED"

    if value in {"excluded", "exclude", "no"}:
        return "EXPLICITLY_EXCLUDED"

    if value in {"partial", "partially included"}:
        return "PARTIALLY_INCLUDED"

    if value in {"alternate", "optional"}:
        return "ALTERNATE_OR_OPTIONAL"

    return "AMBIGUOUS_MAPPING"


def analyze_vendor_scope(
    boq_items: list[dict[str, Any]],
    quotation_items: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Compare vendor quotation items against the original BOQ.

    This version uses exact, case-insensitive item-name matching.
    It preserves source provenance and flags uncertain mappings.
    """

    quotation_by_name: dict[str, list[dict[str, Any]]] = {}

    for quote in quotation_items:
        name = str(quote.get("item") or "").strip()

        if not name:
            continue

        key = name.casefold()
        quotation_by_name.setdefault(key, []).append(quote)

    results = []
    matched_names = set()
    boq_names = {
        str(item.get("item") or "").strip().casefold()
        for item in boq_items
    }

    for boq in boq_items:
        item_name = str(boq.get("item") or "").strip()
        key = item_name.casefold()
        matches = quotation_by_name.get(key, [])

        if not matches:
            results.append({
                "item": item_name,
                "status": "NOT_MENTIONED",
                "source_file": None,
                "source_row": None,
                "issue": "BOQ item not found in vendor quotation.",
            })
            continue

        # Record the name so duplicate rows are not reported again
        # as unmatched quotation items later.
        matched_names.add(key)

        if len(matches) > 1:
            results.append({
                "item": item_name,
                "status": "AMBIGUOUS_MAPPING",
                "source_file": None,
                "source_row": None,
                "issue": "Multiple quotation rows match this BOQ item.",
            })
            continue

        quote = matches[0]
        status = normalize_status(quote.get("status"))

        result = {
            "item": item_name,
            "status": status,
            "source_file": quote.get("_source_file"),
            "source_row": quote.get("_source_row"),
            "issue": None,
        }

        if status == "EXPLICITLY_EXCLUDED":
            result["issue"] = "Vendor explicitly excluded this item."
            results.append(result)
            continue

        if status != "INCLUDED":
            result["issue"] = "Item needs further review."
            results.append(result)
            continue

        try:
            boq_quantity = Decimal(str(boq["quantity"]))
            vendor_quantity = Decimal(str(quote["quantity"]))

            if not boq_quantity.is_finite() or not vendor_quantity.is_finite():
                raise ValueError("Quantity must be finite.")

            if boq_quantity <= 0 or vendor_quantity < 0:
                raise ValueError("BOQ quantity must be positive and vendor quantity non-negative.")

            boq_unit = normalize_unit(str(boq["unit"]))
            vendor_unit = normalize_unit(str(quote["unit"]))

            comparable_quantity = convert_quantity(
                vendor_quantity,
                vendor_unit,
                boq_unit,
            )

            result["boq_quantity"] = boq_quantity
            result["vendor_quantity"] = comparable_quantity
            result["unit"] = boq_unit

            if comparable_quantity != boq_quantity:
                result["status"] = "PARTIALLY_INCLUDED"
                result["issue"] = "Vendor quantity differs from BOQ quantity."

        except (
            KeyError,
            ValueError,
            InvalidOperation,
            UnitConversionError,
        ) as error:
            result["status"] = "AMBIGUOUS_MAPPING"
            result["issue"] = (
                f"Quantity or unit could not be compared: {error}"
            )

        results.append(result)

    # Retain quotation rows that do not match any BOQ item.
    for quote in quotation_items:
        name = str(quote.get("item") or "").strip()
        key = name.casefold()

        if name and key not in matched_names and key not in boq_names:
            results.append({
                "item": name,
                "status": "AMBIGUOUS_MAPPING",
                "source_file": quote.get("_source_file"),
                "source_row": quote.get("_source_row"),
                "issue": "Quotation item does not match any BOQ item.",
            })

    return {
        "total_boq_items": len(boq_items),
        "total_analyzed_items": len(results),
        "items": results,
    }

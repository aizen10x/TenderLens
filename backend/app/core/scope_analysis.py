
from decimal import Decimal, InvalidOperation
from typing import Any

from backend.app.core.units import (
    normalize_unit,
    convert_quantity,
    UnitConversionError,
)


# Controlled aliases: vendor quotation name -> canonical BOQ item name.
# Add new aliases only when they are genuinely equivalent items.
ITEM_ALIASES = {
    "steel": "tmt steel",
}


def normalize_item_name(name: Any) -> str:
    """Normalize an item name and resolve known vendor naming aliases."""
    value = str(name or "").strip().casefold()
    return ITEM_ALIASES.get(value, value)


def normalize_status(status: Any) -> str:
    """Normalize an explicitly supplied vendor inclusion status."""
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


def get_effective_status(quote: dict[str, Any]) -> str:
    """
    Use an explicit status when provided.

    If status is blank, treat the row as included only when all
    basic quotation fields are present.
    """
    raw_status = str(quote.get("status") or "").strip()

    if raw_status:
        return normalize_status(raw_status)

    required_fields = ("quantity", "unit", "rate", "total")

    for field in required_fields:
        value = quote.get(field)

        if value is None or str(value).strip() == "":
            return "AMBIGUOUS_MAPPING"

    return "INCLUDED"


def analyze_vendor_scope(
    boq_items: list[dict[str, Any]],
    quotation_items: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Compare vendor quotation items against the original BOQ.

    Supports exact case-insensitive matching and explicitly configured
    item aliases. Preserves source provenance and flags uncertain mappings.
    """

    quotation_by_name: dict[str, list[dict[str, Any]]] = {}

    for quote in quotation_items:
        name = str(quote.get("item") or "").strip()

        if not name:
            continue

        key = normalize_item_name(name)
        quotation_by_name.setdefault(key, []).append(quote)

    results = []
    matched_quote_ids: set[int] = set()

    for boq in boq_items:
        item_name = str(boq.get("item") or "").strip()
        key = normalize_item_name(item_name)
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

        if len(matches) > 1:
            for quote in matches:
                matched_quote_ids.add(id(quote))

            results.append({
                "item": item_name,
                "status": "AMBIGUOUS_MAPPING",
                "source_file": None,
                "source_row": None,
                "issue": "Multiple quotation rows match this BOQ item.",
            })
            continue

        quote = matches[0]
        matched_quote_ids.add(id(quote))

        status = get_effective_status(quote)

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
                raise ValueError(
                    "BOQ quantity must be positive and vendor quantity non-negative."
                )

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

    # Keep genuinely unmatched quotation rows visible for review.
    for quote in quotation_items:
        if id(quote) in matched_quote_ids:
            continue

        name = str(quote.get("item") or "").strip()

        if name:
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


from pathlib import Path
from decimal import Decimal
from typing import Any

from backend.app.core.ingest import load_tabular_file
from backend.app.core.validation import (
    validate_quotation_item,
    ValidationError,
)
from backend.app.core.scope_analysis import analyze_vendor_scope
from backend.app.core.spec_analysis import analyze_vendor_specifications
from backend.app.core.recommendation import recommend_vendor
from backend.app.core.risk_adjusted_cost import (
    calculate_risk_adjusted_true_cost,
)
from backend.app.core.fix_to_win import analyze_fix_to_win
from backend.app.core.units import (
    normalize_unit,
    convert_quantity,
    UnitConversionError,
)
from backend.app.core.leveled_price import calculate_leveled_price


def _item_key(value: Any) -> str:
    return str(value or "").strip().casefold()


def _validated_item_total(
    item: dict[str, Any],
) -> Decimal | None:
    """Return a validated item total, or None if validation fails."""

    try:
        result = validate_quotation_item(item)

        if result["status"] != "INCLUDED":
            return None

        return result["total"]

    except ValidationError:
        return None


def _estimate_item_costs(
    boq_item: dict[str, Any],
    other_vendor_rows: list[dict[str, Any]],
) -> list[Decimal]:
    """Find comparable, validated prices from other vendors."""

    estimates = []

    for quote in other_vendor_rows:

        if _item_key(quote.get("item")) != _item_key(
            boq_item.get("item")
        ):
            continue

        if str(quote.get("status", "")).strip().lower() not in {
            "included", "include", "yes"
        }:
            continue

        try:
            validation = validate_quotation_item(quote)

            boq_quantity = Decimal(str(boq_item["quantity"]))
            vendor_quantity = validation["quantity"]

            boq_unit = normalize_unit(str(boq_item["unit"]))
            vendor_unit = normalize_unit(str(quote["unit"]))

            comparable_quantity = convert_quantity(
                vendor_quantity,
                vendor_unit,
                boq_unit,
            )

            if comparable_quantity != boq_quantity:
                continue

            estimates.append(validation["total"])

        except (
            ValidationError,
            KeyError,
            ValueError,
            UnitConversionError,
        ):
            continue

    return estimates


def run_usp1(
    boq_file: str | Path,
    vendor_files: dict[str, str | Path],
) -> dict[str, Any]:
    """
    Run the complete TenderLens analysis workflow.

    USP1: Scope analysis and Leveled Price.
    USP2: Specification analysis.
    USP3 Part A: Risk-Adjusted True Cost.
    USP3 Part B: Explainable Award Recommendation.
    USP3 Part C: Fix-to-Win Advisor.
    """

    boq_items = load_tabular_file(boq_file)

    if not vendor_files:
        raise ValueError("At least one vendor quotation is required.")

    vendor_data = {}

    for vendor_name, file_path in vendor_files.items():
        vendor_data[vendor_name] = load_tabular_file(file_path)

    results = {}

    for vendor_name, quotation_items in vendor_data.items():

        # USP1: Scope analysis
        scope = analyze_vendor_scope(
            boq_items,
            quotation_items,
        )

        # USP2: Specification analysis
        specification_analysis = analyze_vendor_specifications(
            boq_items,
            quotation_items,
        )

        boq_lookup = {
            _item_key(item.get("item")): item
            for item in boq_items
        }

        scope_lookup = {
            _item_key(item.get("item")): item
            for item in scope["items"]
        }

        quoted_total = Decimal("0")
        validation_errors = []
        adjustments = []

        # Calculate valid included item totals.
        for quote in quotation_items:

            key = _item_key(quote.get("item"))

            if key not in boq_lookup:
                continue

            scope_item = scope_lookup.get(key)

            if not scope_item or scope_item["status"] != "INCLUDED":
                continue

            try:
                validation = validate_quotation_item(quote)

                if validation["status"] == "INCLUDED":
                    quoted_total += validation["total"]

            except ValidationError as error:
                validation_errors.append({
                    "item": quote.get("item"),
                    "error": str(error),
                })

        # Estimate excluded or unmentioned BOQ items.
        for boq_item in boq_items:

            key = _item_key(boq_item.get("item"))
            scope_item = scope_lookup.get(key)

            if not scope_item:
                continue

            status = scope_item["status"]

            if status not in {
                "EXPLICITLY_EXCLUDED",
                "NOT_MENTIONED",
            }:
                continue

            other_rows = []

            for other_vendor, rows in vendor_data.items():
                if other_vendor != vendor_name:
                    other_rows.extend(rows)

            estimates = _estimate_item_costs(
                boq_item,
                other_rows,
            )

            if estimates:
                low = min(estimates)
                high = max(estimates)
                base = sum(estimates) / Decimal(len(estimates))

                adjustments.append({
                    "description": boq_item["item"],
                    "low": low,
                    "base": base,
                    "high": high,
                    "source": "Estimated from other vendors",
                })

            else:
                adjustments.append({
                    "description": boq_item["item"],
                    "low": None,
                    "base": None,
                    "high": None,
                    "source": "Unresolved",
                })

        # Invalid included items remain unresolved.
        for error in validation_errors:
            adjustments.append({
                "description": error["item"],
                "low": None,
                "base": None,
                "high": None,
                "source": "Unresolved",
            })

        # USP1: Leveled Price calculation
        leveled_price = calculate_leveled_price(
            quoted_total,
            adjustments,
        )

        # USP3 Part A: Risk-Adjusted True Cost
        risk_adjusted_true_cost = (
            calculate_risk_adjusted_true_cost(leveled_price)
        )

        results[vendor_name] = {
            "quoted_total": quoted_total,
            "scope_analysis": scope,
            "validation_errors": validation_errors,
            "leveled_price": leveled_price,
            "specification_analysis": specification_analysis,
            "risk_adjusted_true_cost": risk_adjusted_true_cost,
        }

    # USP3 Part B: Explainable Award Recommendation
    recommendation = recommend_vendor(results)

    # USP3 Part C: Fix-to-Win Advisor
    fix_to_win = analyze_fix_to_win(
        boq_items=boq_items,
        vendors=results,
        vendor_rows=vendor_data,
        recommendation=recommendation,
    )

    return {
        "boq_file": Path(boq_file).name,
        "vendor_count": len(vendor_files),
        "vendors": results,
        "recommendation": recommendation,
        "fix_to_win": fix_to_win,
    }


from pathlib import Path
from decimal import Decimal
from typing import Any
import uuid

from backend.app.core.ingest import load_tabular_file
from backend.app.core.validation import validate_quotation_item, ValidationError
from backend.app.core.scope_analysis import (
    analyze_vendor_scope,
    normalize_item_name,
    get_effective_status,
)
from backend.app.core.spec_analysis import analyze_vendor_specifications
from backend.app.core.recommendation import recommend_vendor
from backend.app.core.risk_adjusted_cost import calculate_risk_adjusted_true_cost
from backend.app.core.fix_to_win import analyze_fix_to_win
from backend.app.core.units import normalize_unit, convert_quantity, UnitConversionError
from backend.app.core.leveled_price import calculate_leveled_price
from backend.app.core.bid_similarity_detector import detect_bid_similarity


def _item_key(value: Any) -> str:
    """Return a canonical item key, including configured aliases."""
    return normalize_item_name(value)


def _estimate_missing_quantity_costs(
    boq_item: dict[str, Any],
    missing_quantity: Decimal,
    other_vendor_data: dict[str, list[dict[str, Any]]],
) -> list[Decimal]:
    """Estimate missing BOQ quantity using comparable rates from other vendors."""
    estimates: list[Decimal] = []
    boq_item_key = _item_key(boq_item.get("item"))
    boq_unit = normalize_unit(str(boq_item["unit"]))

    if missing_quantity <= 0:
        return estimates

    for _vendor_name, quotation_rows in other_vendor_data.items():
        for quote in quotation_rows:
            if _item_key(quote.get("item")) != boq_item_key:
                continue

            if get_effective_status(quote) not in {
                "INCLUDED", "PARTIALLY_INCLUDED"
            }:
                continue

            try:
                validation = validate_quotation_item(quote)
                if validation["status"] != "INCLUDED":
                    continue

                vendor_quantity = validation["quantity"]
                if vendor_quantity <= 0:
                    continue

                vendor_unit = normalize_unit(str(quote["unit"]))
                comparable_quantity = convert_quantity(
                    vendor_quantity, vendor_unit, boq_unit
                )
                if comparable_quantity <= 0:
                    continue

                rate_per_boq_unit = validation["total"] / comparable_quantity
                estimates.append(rate_per_boq_unit * missing_quantity)

                # One estimate per other vendor for this BOQ item.
                break

            except (
                ValidationError,
                KeyError,
                ValueError,
                UnitConversionError,
            ):
                continue

    return estimates


def run_usp1_from_data(
    boq_items: list[dict[str, Any]],
    vendor_data: dict[str, list[dict[str, Any]]],
    boq_file_name: str = "BOQ",
    specification_requirements: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Run the complete TenderLens analysis using already-extracted data.

    Supports both tabular file rows and Gemini-extracted quotation rows.
    Does not create temporary files.
    """
    if not vendor_data:
        raise ValueError("At least one vendor quotation is required.")

    # Apply explicitly matched requirements from an uploaded specification PDF.
    if specification_requirements:
        boq_items = [dict(item) for item in boq_items]

        for boq_item in boq_items:
            item_name = str(boq_item.get("item", "")).strip()
            document_requirement = specification_requirements.get(item_name)

            if document_requirement:
                boq_item["required_spec"] = document_requirement["required_spec"]

    # Generate a unique ID for this analysis.
    analysis_id = str(uuid.uuid4())

    results: dict[str, Any] = {}

    for vendor_name, quotation_items in vendor_data.items():
        scope = analyze_vendor_scope(boq_items, quotation_items)

        specification_analysis = analyze_vendor_specifications(
            boq_items, quotation_items
        )

        scope_lookup = {
            _item_key(item.get("item")): item
            for item in scope["items"]
        }

        quoted_total = Decimal("0")
        validation_errors: list[dict[str, Any]] = []
        adjustments: list[dict[str, Any]] = []

        # Actual quoted totals include valid partial quantities too.
        for quote in quotation_items:
            scope_item = scope_lookup.get(_item_key(quote.get("item")))
            if not scope_item or scope_item["status"] not in {
                "INCLUDED", "PARTIALLY_INCLUDED"
            }:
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

        # Estimate only the missing portion of each BOQ item.
        for boq_item in boq_items:
            scope_item = scope_lookup.get(_item_key(boq_item.get("item")))
            if not scope_item:
                continue

            status = scope_item["status"]

            if status == "PARTIALLY_INCLUDED":
                boq_quantity = Decimal(str(scope_item["boq_quantity"]))
                vendor_quantity = Decimal(str(scope_item["vendor_quantity"]))
                missing_quantity = max(
                    Decimal("0"), boq_quantity - vendor_quantity
                )
            elif status in {"EXPLICITLY_EXCLUDED", "NOT_MENTIONED"}:
                missing_quantity = Decimal(str(boq_item["quantity"]))
            else:
                continue

            if missing_quantity <= 0:
                continue

            other_vendor_data = {
                name: rows
                for name, rows in vendor_data.items()
                if name != vendor_name
            }

            estimates = _estimate_missing_quantity_costs(
                boq_item, missing_quantity, other_vendor_data
            )

            if estimates:
                low = min(estimates)
                high = max(estimates)
                base = sum(estimates, Decimal("0")) / Decimal(len(estimates))
                adjustments.append({
                    "description": boq_item["item"],
                    "low": low,
                    "base": base,
                    "high": high,
                    "source": "Estimated from other vendors",
                    "missing_quantity": missing_quantity,
                    "unit": boq_item["unit"],
                })
            else:
                adjustments.append({
                    "description": boq_item["item"],
                    "low": None,
                    "base": None,
                    "high": None,
                    "source": "Unresolved",
                    "missing_quantity": missing_quantity,
                    "unit": boq_item["unit"],
                })

        # Invalid financial rows remain unresolved.
        for error in validation_errors:
            adjustments.append({
                "description": error["item"],
                "low": None,
                "base": None,
                "high": None,
                "source": "Unresolved",
            })

        leveled_price = calculate_leveled_price(quoted_total, adjustments)
        risk_adjusted_true_cost = calculate_risk_adjusted_true_cost(
            leveled_price
        )

        results[vendor_name] = {
            "quoted_total": quoted_total,
            "scope_analysis": scope,
            "validation_errors": validation_errors,
            "leveled_price": leveled_price,
            "specification_analysis": specification_analysis,
            "risk_adjusted_true_cost": risk_adjusted_true_cost,
        }

    recommendation = recommend_vendor(results)

    fix_to_win = analyze_fix_to_win(
        boq_items=boq_items,
        vendors=results,
        vendor_rows=vendor_data,
        recommendation=recommendation,
    )

    bid_similarity_analysis = detect_bid_similarity(vendor_data)

    return {
        "analysis_id": analysis_id,
        "boq_file": Path(boq_file_name).name,
        "vendor_count": len(vendor_data),
        "vendors": results,
        "recommendation": recommendation,
        "fix_to_win": fix_to_win,
        "bid_similarity_analysis": bid_similarity_analysis,
    }


def run_usp1(
    boq_file: str | Path,
    vendor_files: dict[str, str | Path],
    specification_requirements: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Load CSV/Excel files and run the complete TenderLens analysis.
    Existing file-based API remains backward compatible.
    """
    if not vendor_files:
        raise ValueError("At least one vendor quotation is required.")

    boq_items = load_tabular_file(boq_file)

    vendor_data = {
        vendor_name: load_tabular_file(file_path)
        for vendor_name, file_path in vendor_files.items()
    }

    return run_usp1_from_data(
        boq_items=boq_items,
        vendor_data=vendor_data,
        boq_file_name=Path(boq_file).name,
        specification_requirements=specification_requirements,
    )

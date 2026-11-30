
from decimal import Decimal, InvalidOperation
from typing import Any

from backend.app.core.units import (
    normalize_unit,
    convert_quantity,
    UnitConversionError,
)


class FixToWinError(Exception):
    """Raised when Fix-to-Win analysis cannot be completed safely."""


def _decimal(value: Any, field: str) -> Decimal:
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise FixToWinError(f"{field} must be a valid number.")

    if not number.is_finite():
        raise FixToWinError(f"{field} must be finite.")

    return number


def _item_key(value: Any) -> str:
    return str(value or "").strip().casefold()


def _included(row: dict[str, Any]) -> bool:
    return str(row.get("status", "")).strip().lower() in {
        "included", "include", "yes"
    }


def _validated_rate(row: dict[str, Any]) -> Decimal | None:
    if not _included(row):
        return None

    try:
        quantity = _decimal(row.get("quantity"), "Quantity")
        rate = _decimal(row.get("rate"), "Rate")
        total = _decimal(row.get("total"), "Total")

        if quantity <= 0 or rate < 0 or total < 0:
            return None

        if quantity * rate != total:
            return None

        return rate
    except FixToWinError:
        return None


def _comparable_rate(
    boq_item: dict[str, Any],
    quote: dict[str, Any],
) -> Decimal | None:
    if _item_key(boq_item.get("item")) != _item_key(
        quote.get("item")
    ):
        return None

    rate = _validated_rate(quote)
    if rate is None:
        return None

    try:
        boq_quantity = _decimal(
            boq_item.get("quantity"), "BOQ quantity"
        )
        quote_quantity = _decimal(
            quote.get("quantity"), "Vendor quantity"
        )

        boq_unit = normalize_unit(str(boq_item.get("unit", "")))
        quote_unit = normalize_unit(str(quote.get("unit", "")))

        converted_quantity = convert_quantity(
            quote_quantity,
            quote_unit,
            boq_unit,
        )

        if converted_quantity != boq_quantity:
            return None

        # Convert unit rate to the BOQ unit if units differ.
        converted_rate = rate

        if quote_unit != boq_unit:
            one_quote_unit_in_boq_units = convert_quantity(
                Decimal("1"),
                quote_unit,
                boq_unit,
            )
            converted_rate = rate / one_quote_unit_in_boq_units

        return converted_rate

    except (FixToWinError, UnitConversionError, ValueError):
        return None


def _estimate_fix(
    boq_item: dict[str, Any],
    vendor_rows: list[dict[str, Any]],
    other_vendor_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    item_name = boq_item.get("item")
    vendor_rate = None

    for row in vendor_rows:
        if _item_key(row.get("item")) == _item_key(item_name):
            vendor_rate = _comparable_rate(boq_item, row)
            if vendor_rate is not None:
                break

    if vendor_rate is None:
        return {
            "item": item_name,
            "status": "UNRESOLVED",
            "low": None,
            "base": None,
            "high": None,
            "source": "No validated comparable vendor rate.",
        }

    alternative_rates = []

    for row in other_vendor_rows:
        rate = _comparable_rate(boq_item, row)
        if rate is not None and rate >= vendor_rate:
            alternative_rates.append(rate)

    if not alternative_rates:
        return {
            "item": item_name,
            "status": "UNRESOLVED",
            "low": None,
            "base": None,
            "high": None,
            "source": "No comparable alternative vendor rate.",
        }

    quantity = _decimal(boq_item.get("quantity"), "BOQ quantity")

    costs = [
        (rate - vendor_rate) * quantity
        for rate in alternative_rates
    ]

    low = min(costs)
    high = max(costs)
    base = sum(costs) / Decimal(len(costs))

    return {
        "item": item_name,
        "status": "ESTIMATED",
        "low": low,
        "base": base,
        "high": high,
        "source": "Estimated from other vendors",
    }


def _scope_blockers(
    vendor: dict[str, Any],
) -> list[dict[str, Any]]:
    blockers = []
    scope = vendor.get("scope_analysis") or {}

    blocking_statuses = {
        "EXPLICITLY_EXCLUDED",
        "NOT_MENTIONED",
        "PARTIALLY_INCLUDED",
        "AMBIGUOUS_MAPPING",
    }

    for item in scope.get("items", []):
        status = str(item.get("status", "")).upper()

        if status in blocking_statuses:
            blockers.append({
                "item": item.get("item"),
                "type": "SCOPE",
                "status": status,
                "issue": item.get("issue"),
            })

    return blockers


def _spec_blockers(
    vendor: dict[str, Any],
) -> list[dict[str, Any]]:
    blockers = []
    specification = vendor.get("specification_analysis") or {}

    for item in specification.get("items", []):
        classification = str(
            item.get("classification", "")
        ).upper()

        if classification not in {"COMPLIANT", "NOT_COMPARABLE"}:
            blockers.append({
                "item": item.get("item"),
                "type": "SPECIFICATION",
                "status": classification,
                "required_spec": item.get("required_spec"),
                "offered_spec": (
                    None
                    if (
                        item.get("offered_spec") is None
                        or (
                            isinstance(item.get("offered_spec"), float)
                            and item.get("offered_spec") != item.get("offered_spec")
                        )
                    )
                    else item.get("offered_spec")
                ),
                "reason": item.get("reason"),
            })

    return blockers


def _price(vendor: dict[str, Any]) -> dict[str, Decimal | None]:
    price = vendor.get("leveled_price") or {}

    def optional(field: str) -> Decimal | None:
        value = price.get(field)
        return None if value is None else _decimal(value, field)

    return {
        "low": optional("leveled_low"),
        "base": optional("leveled_base"),
        "high": optional("leveled_high"),
    }


def _fix_to_win_vendor(
    vendor_name: str,
    vendor: dict[str, Any],
    primary_name: str,
    primary: dict[str, Any],
    boq_items: list[dict[str, Any]],
    vendor_rows: list[dict[str, Any]],
    all_vendor_rows: dict[str, list[dict[str, Any]]],
    recommendation: dict[str, Any],
) -> dict[str, Any]:
    blockers = _scope_blockers(vendor) + _spec_blockers(vendor)

    vendor_price = _price(vendor)
    primary_price = _price(primary)

    is_primary = vendor_name == primary_name

    fixes = []
    unresolved = []

    # Explicit exclusions already included in Leveled Price
    # are blockers, but must not be charged a second time.
    for blocker in blockers:
        if blocker["type"] == "SCOPE":
            item_name = blocker.get("item")
            leveled_adjustments = (
                vendor.get("leveled_price", {}).get("adjustments", [])
            )

            already_adjusted = any(
                _item_key(adjustment.get("description"))
                == _item_key(item_name)
                for adjustment in leveled_adjustments
            )

            if already_adjusted:
                blocker["cost_treatment"] = (
                    "Already included in Leveled Price; "
                    "vendor confirmation required. Not double-counted."
                )

    # Estimate only specification downgrade fixes.
    for blocker in blockers:
        if blocker["type"] != "SPECIFICATION":
            continue

        if blocker["status"] != "DOWNGRADE":
            unresolved.append({
                "item": blocker["item"],
                "reason": "Required specification or price is unresolved.",
            })
            continue

        boq_item = next(
            (
                item for item in boq_items
                if _item_key(item.get("item"))
                == _item_key(blocker.get("item"))
            ),
            None,
        )

        if boq_item is None:
            unresolved.append({
                "item": blocker["item"],
                "reason": "Matching BOQ item not found.",
            })
            continue

        other_rows = []

        for other_name, rows in all_vendor_rows.items():
            if other_name != vendor_name:
                other_rows.extend(rows)

        estimate = _estimate_fix(
            boq_item,
            vendor_rows,
            other_rows,
        )

        fixes.append(estimate)

        if estimate["status"] == "UNRESOLVED":
            unresolved.append({
                "item": blocker["item"],
                "reason": estimate["source"],
            })

    break_even = {
        "low": None,
        "base": None,
        "high": None,
    }

    if (
        not is_primary
        and primary_price["base"] is not None
        and vendor_price["low"] is not None
        and vendor_price["base"] is not None
        and vendor_price["high"] is not None
        and vendor_price["base"] < primary_price["base"]
    ):
        break_even = {
            "low": primary_price["base"] - vendor_price["high"],
            "base": primary_price["base"] - vendor_price["base"],
            "high": primary_price["base"] - vendor_price["low"],
        }

    priced_fixes = [
        fix for fix in fixes if fix["status"] == "ESTIMATED"
    ]

    fix_low = sum(
        (fix["low"] for fix in priced_fixes),
        Decimal("0"),
    )
    fix_base = sum(
        (fix["base"] for fix in priced_fixes),
        Decimal("0"),
    )
    fix_high = sum(
        (fix["high"] for fix in priced_fixes),
        Decimal("0"),
    )

    if is_primary:
        status = "PRIMARY_PICK"
    elif not priced_fixes and unresolved:
        status = "UNRESOLVED"
    elif (
        break_even["low"] is not None
        and fix_low > break_even["high"]
    ):
        status = "UNLIKELY"
    elif unresolved:
        status = "POSSIBLE_CONTENDER"
    elif (
        break_even["low"] is not None
        and fix_high < break_even["low"]
    ):
        status = "CONTENDER"
    else:
        status = "UNLIKELY"

    price_cut_target = None

    if not is_primary and vendor_price["base"] is not None:
        if vendor_price["base"] > primary_price["base"]:
            gap = vendor_price["base"] - primary_price["base"]
            price_cut_target = {
                "must_be_more_than": gap,
                "target_price": (
                    "Vendor must reduce its Leveled base price "
                    "to strictly below the primary pick."
                ),
            }

    if price_cut_target is not None:
        status = "PRICE_CUT_REQUIRED"

    return {
        "vendor": vendor_name,
        "is_primary_pick": is_primary,
        "current_decision_unchanged": True,
        "blockers": blockers,
        "fix_estimates": fixes,
        "unresolved_items": unresolved,
        "break_even_budget": break_even,
        "estimated_fix_cost": {
            "low": fix_low,
            "base": fix_base,
            "high": fix_high,
        },
        "price_cut_target": price_cut_target,
        "contender_status": status,
        "clarification_draft": (
            "Please re-quote M25 concrete, confirm the TMT steel "
            "grade and its price, and provide a priced scaffolding "
            "scope. Please submit a revised quotation."
            if vendor_name != primary_name and blockers
            else None
        ),
        "warning": (
            "Advisory only. This analysis does not change technical "
            "eligibility or the award recommendation. A revised quote "
            "must be uploaded and analyzed again."
        ),
    }


def analyze_fix_to_win(
    boq_items: list[dict[str, Any]],
    vendors: dict[str, dict[str, Any]],
    vendor_rows: dict[str, list[dict[str, Any]]],
    recommendation: dict[str, Any],
) -> dict[str, Any]:
    """Generate deterministic Fix-to-Win advice without changing awards."""

    if not vendors:
        raise FixToWinError("No vendor results were provided.")

    primary = recommendation.get("primary_pick")

    if not primary:
        return {
            "status": "NO_PRIMARY_PICK",
            "vendors": {},
            "explanation": "Fix-to-Win requires a primary recommendation.",
        }

    primary_name = primary["vendor"]

    if primary_name not in vendors:
        raise FixToWinError("Primary vendor was not found.")

    results = {}

    for vendor_name, vendor in vendors.items():
        results[vendor_name] = _fix_to_win_vendor(
            vendor_name=vendor_name,
            vendor=vendor,
            primary_name=primary_name,
            primary=vendors[primary_name],
            boq_items=boq_items,
            vendor_rows=vendor_rows.get(vendor_name, []),
            all_vendor_rows=vendor_rows,
            recommendation=recommendation,
        )

    return {
        "status": "SUCCESS",
        "primary_vendor": primary_name,
        "vendors": results,
        "explanation": (
            "Fix-to-Win estimates are advisory and use comparable "
            "vendor quotations. Unknown costs remain unresolved."
        ),
    }

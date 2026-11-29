
from decimal import Decimal, InvalidOperation
from typing import Any


class LeveledPriceError(Exception):
    """Raised when a Leveled Price cannot be calculated safely."""


def to_decimal(value: Any, field_name: str) -> Decimal:
    """Safely convert a value into Decimal."""

    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise LeveledPriceError(
            f"{field_name} must be a valid number."
        )

    if not number.is_finite():
        raise LeveledPriceError(
            f"{field_name} must be finite."
        )

    return number


def calculate_leveled_price(
    quoted_total: Decimal | int | float | str,
    adjustments: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Calculate low, base and high Leveled Price.

    Vendor-provided adjustments can be treated as confirmed.
    Estimated adjustments are included in the calculation but
    make the overall price partial.

    Missing adjustment values are never treated as zero.
    """

    quoted = to_decimal(quoted_total, "Quoted total")

    if quoted < 0:
        raise LeveledPriceError(
            "Quoted total cannot be negative."
        )

    adjustments = adjustments or []

    low_total = quoted
    base_total = quoted
    high_total = quoted

    adjustment_details = []
    unresolved_items = []
    estimated_items = []

    for adjustment in adjustments:

        description = adjustment.get(
            "description",
            "Unspecified adjustment",
        )

        source = str(
            adjustment.get("source", "Unresolved")
        ).strip()

        source_normalized = source.casefold().replace("_", "-")

        low_value = adjustment.get("low")
        base_value = adjustment.get("base")
        high_value = adjustment.get("high")

        # Missing cost values must not be silently treated as zero.
        if (
            low_value is None
            or base_value is None
            or high_value is None
        ):
            unresolved_items.append(description)

            adjustment_details.append({
                "description": description,
                "source": "Unresolved",
                "status": "UNRESOLVED",
            })
            continue

        low = to_decimal(low_value, f"{description} low")
        base = to_decimal(base_value, f"{description} base")
        high = to_decimal(high_value, f"{description} high")

        if low < 0 or not low <= base <= high:
            raise LeveledPriceError(
                f"Invalid low/base/high range for {description}."
            )

        # Include the adjustment in all price calculations.
        low_total += low
        base_total += base
        high_total += high

        is_vendor_confirmed = (
            source_normalized in {
                "vendor-provided",
                "vendor provided",
                "vendor-confirmed",
                "vendor confirmed",
            }
        )

        if is_vendor_confirmed:
            status = "CONFIRMED"
        else:
            status = "ESTIMATED"
            estimated_items.append(description)

        adjustment_details.append({
            "description": description,
            "low": low,
            "base": base,
            "high": high,
            "source": source,
            "status": status,
        })

    is_partial = bool(unresolved_items or estimated_items)

    if unresolved_items:
        price_status = "PARTIAL_LOWER_BOUND"
    elif estimated_items:
        price_status = "PARTIAL_ESTIMATED"
    else:
        price_status = "COMPLETE"

    return {
        "quoted_price": quoted,
        "leveled_low": low_total,
        "leveled_base": base_total,
        "leveled_high": high_total,
        "is_partial": is_partial,
        "price_status": price_status,
        "adjustments": adjustment_details,
        "unresolved_items": unresolved_items,
        "estimated_items": estimated_items,
    }

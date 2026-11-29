
from decimal import Decimal, InvalidOperation
from typing import Any


class ValidationError(Exception):
    """Raised when quotation financial data is invalid."""


def parse_number(value: Any, field_name: str) -> Decimal:
    """Convert a value into a valid Decimal number."""

    if value is None or str(value).strip() == "":
        raise ValidationError(f"{field_name} is missing.")

    try:
        number = Decimal(str(value).strip().replace(",", ""))
    except (InvalidOperation, ValueError):
        raise ValidationError(
            f"{field_name} must be a valid number. Received: {value}"
        )

    if not number.is_finite():
        raise ValidationError(f"{field_name} must be finite.")

    return number


def validate_quotation_item(item: dict[str, Any]) -> dict[str, Any]:
    """
    Validate one vendor quotation item.

    Explicitly excluded items may have blank financial fields.
    Missing or invalid prices are never silently treated as zero.
    """

    status = str(item.get("status") or "").strip().lower()

    if status == "excluded":
        return {
            "valid": True,
            "status": "EXPLICITLY_EXCLUDED",
            "message": "Item explicitly excluded by vendor.",
        }

    quantity = parse_number(item.get("quantity"), "Quantity")
    rate = parse_number(item.get("rate"), "Rate")
    total = parse_number(item.get("total"), "Total")

    if quantity <= 0:
        raise ValidationError("Quantity must be greater than zero.")

    if rate < 0:
        raise ValidationError("Rate cannot be negative.")

    if total < 0:
        raise ValidationError("Total cannot be negative.")

    expected_total = quantity * rate

    if expected_total != total:
        raise ValidationError(
            f"Total mismatch for {item.get('item', 'Unknown item')}: "
            f"expected {expected_total}, received {total}."
        )

    return {
        "valid": True,
        "status": "INCLUDED",
        "quantity": quantity,
        "rate": rate,
        "total": total,
        "message": "Financial values validated successfully.",
    }

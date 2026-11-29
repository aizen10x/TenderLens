
from decimal import Decimal, InvalidOperation
import re


class UnitConversionError(Exception):
    """Raised when a unit cannot be safely normalized or converted."""


# All supported units and their canonical names
UNIT_ALIASES = {
    # Weight
    "kg": "kg",
    "kgs": "kg",
    "kilogram": "kg",
    "kilograms": "kg",

    # Metric ton
    "ton": "metric_ton",
    "tons": "metric_ton",
    "tonne": "metric_ton",
    "tonnes": "metric_ton",
    "metric_ton": "metric_ton",
    "metric ton": "metric_ton",
    "metric tons": "metric_ton",

    # Bags
    "bag": "bag",
    "bags": "bag",

    # Volume
    "cum": "m3",
    "m3": "m3",
    "cubic meter": "m3",
    "cubic meters": "m3",
    "cubic metre": "m3",
    "cubic metres": "m3",

    # Other
    "lot": "lot",
    "lots": "lot",
}


def normalize_unit(unit: str) -> str:
    """Convert different spellings into one canonical unit."""

    if not isinstance(unit, str) or not unit.strip():
        raise UnitConversionError("Unit is missing.")

    cleaned = re.sub(r"\s+", " ", unit.strip().lower())

    if cleaned not in UNIT_ALIASES:
        raise UnitConversionError(f"Unsupported unit: {unit}")

    return UNIT_ALIASES[cleaned]


def convert_quantity(
    quantity: Decimal | int | float | str,
    from_unit: str,
    to_unit: str,
) -> Decimal:
    """
    Convert quantities between compatible units.

    Supported:
    KG <-> Metric Ton

    Unsupported conversions are never guessed.
    """

    source = normalize_unit(from_unit)
    target = normalize_unit(to_unit)

    try:
        amount = Decimal(str(quantity))
    except (InvalidOperation, ValueError):
        raise UnitConversionError(
            f"Invalid quantity: {quantity}"
        )

    if not amount.is_finite():
        raise UnitConversionError("Quantity must be finite.")

    if amount < 0:
        raise UnitConversionError("Quantity cannot be negative.")

    # Same unit: no conversion required
    if source == target:
        return amount

    conversions = {
        ("kg", "metric_ton"): Decimal("0.001"),
        ("metric_ton", "kg"): Decimal("1000"),
    }

    factor = conversions.get((source, target))

    if factor is None:
        raise UnitConversionError(
            f"Cannot safely convert {source} to {target}."
        )

    return amount * factor

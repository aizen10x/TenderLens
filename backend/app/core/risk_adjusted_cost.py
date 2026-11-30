
from decimal import Decimal, InvalidOperation
from typing import Any


class RiskAdjustedCostError(Exception):
    """Raised when risk-adjusted cost cannot be calculated safely."""


def _to_decimal(value: Any, field_name: str) -> Decimal:
    """Convert a value to a finite Decimal."""

    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise RiskAdjustedCostError(
            f"{field_name} must be a valid number."
        )

    if not number.is_finite():
        raise RiskAdjustedCostError(
            f"{field_name} must be finite."
        )

    return number


def calculate_risk_adjusted_true_cost(
    leveled_price: dict[str, Any],
) -> dict[str, Any]:
    """
    Calculate Risk-Adjusted True Cost using existing
    Leveled Price scenarios.

    Important:
    - Does not modify Leveled Price.
    - Does not invent missing costs.
    - Unresolved costs remain unresolved.
    - Does not treat a lower-bound amount as a complete cost.
    - Does not generate unsupported probabilities or P50/P90.
    """

    if not isinstance(leveled_price, dict):
        raise RiskAdjustedCostError(
            "Leveled Price must be a dictionary."
        )

    low_value = leveled_price.get("leveled_low")
    base_value = leveled_price.get("leveled_base")
    high_value = leveled_price.get("leveled_high")

    if low_value is None or base_value is None:
        raise RiskAdjustedCostError(
            "Leveled low and base prices are required."
        )

    low = _to_decimal(low_value, "Leveled low price")
    base = _to_decimal(base_value, "Leveled base price")

    if low < 0 or base < 0 or low > base:
        raise RiskAdjustedCostError(
            "Invalid low/base price range."
        )

    unresolved_items = list(
        leveled_price.get("unresolved_items") or []
    )

    estimated_items = list(
        leveled_price.get("estimated_items") or []
    )

    adjustments = list(
        leveled_price.get("adjustments") or []
    )

    # Unknown costs must never be treated as zero.
    # Therefore, a complete high estimate cannot be claimed.
    if unresolved_items:
        high = None
        cost_status = "PARTIAL_LOWER_BOUND"
        is_complete = False

    else:
        if high_value is None:
            raise RiskAdjustedCostError(
                "Leveled high price is required when no unresolved items exist."
            )

        high = _to_decimal(high_value, "Leveled high price")

        if high < base:
            raise RiskAdjustedCostError(
                "High price cannot be lower than base price."
            )

        if estimated_items:
            cost_status = "PARTIAL_ESTIMATED"
            is_complete = False
        else:
            cost_status = "COMPLETE"
            is_complete = True

    assumptions = []

    for adjustment in adjustments:
        if not isinstance(adjustment, dict):
            continue

        assumptions.append({
            "item": adjustment.get("description"),
            "source": adjustment.get("source", "Unresolved"),
            "status": adjustment.get("status", "UNRESOLVED"),
            "low": adjustment.get("low"),
            "base": adjustment.get("base"),
            "high": adjustment.get("high"),
        })

    if estimated_items:
        explanation = (
            "Cost scenarios include estimates from other vendors. "
            "These values are indicative and require confirmation."
        )

    elif unresolved_items:
        explanation = (
            "Some costs are unresolved. Displayed amounts are lower bounds, "
            "not complete project costs."
        )

    else:
        explanation = (
            "All known adjustments are confirmed. "
            "Low, base and high scenarios are based on available pricing."
        )

    return {
        "method": "LEVELED_PRICE_SCENARIO_ANALYSIS",
        "cost_status": cost_status,
        "is_complete": is_complete,

        "risk_adjusted_true_cost": {
            "low": low,
            "base": base,
            "high": high,
        },

        "unresolved_items": unresolved_items,
        "estimated_items": estimated_items,
        "assumptions": assumptions,

        "probability_analysis": {
            "available": False,
            "p50": None,
            "p90": None,
            "reason": (
                "No defensible probability distribution or historical "
                "simulation data has been supplied."
            ),
        },

        "explanation": explanation,
    }

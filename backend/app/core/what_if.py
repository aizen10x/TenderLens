
from copy import deepcopy
from decimal import Decimal, InvalidOperation
from typing import Any

from backend.app.core.recommendation import recommend_vendor


class WhatIfError(Exception):
    """Raised when a What-If scenario cannot be evaluated safely."""


def simulate_price_reduction(
    vendors: dict[str, dict[str, Any]],
    vendor_name: str,
    reduction: Any,
) -> dict[str, Any]:
    """
    Simulate a vendor price reduction without changing
    the original analysis data.
    """

    if vendor_name not in vendors:
        raise WhatIfError("Selected vendor was not found.")

    try:
        reduction_amount = Decimal(str(reduction))
    except (InvalidOperation, ValueError, TypeError):
        raise WhatIfError("Price reduction must be a valid number.")

    if not reduction_amount.is_finite() or reduction_amount <= 0:
        raise WhatIfError("Price reduction must be greater than zero.")

    simulated_vendors = deepcopy(vendors)
    selected_vendor = simulated_vendors[vendor_name]

    quoted_total = Decimal(str(selected_vendor["quoted_total"]))

    if reduction_amount > quoted_total:
        raise WhatIfError(
            "Price reduction cannot exceed the vendor's quoted total."
        )

    leveled_price = selected_vendor.get("leveled_price")

    if not isinstance(leveled_price, dict):
        raise WhatIfError("Vendor Leveled Price data is unavailable.")

    for field in ("leveled_low", "leveled_base", "leveled_high"):
        value = leveled_price.get(field)

        if value is None:
            raise WhatIfError(
                "Complete Leveled Price data is required for this scenario."
            )

        new_value = Decimal(str(value)) - reduction_amount

        if new_value < 0:
            raise WhatIfError(
                "Reduction would make a Leveled Price negative."
            )

        leveled_price[field] = new_value

    selected_vendor["quoted_total"] = (
        quoted_total - reduction_amount
    )

    original_recommendation = recommend_vendor(vendors)
    simulated_recommendation = recommend_vendor(simulated_vendors)

    original_pick = original_recommendation.get("primary_pick") or {}
    simulated_pick = simulated_recommendation.get("primary_pick") or {}

    return {
        "scenario_type": "PRICE_REDUCTION",
        "hypothetical": True,
        "vendor": vendor_name,
        "price_reduction": reduction_amount,
        "original_quoted_price": quoted_total,
        "simulated_quoted_price": selected_vendor["quoted_total"],
        "original_primary_pick": original_pick.get("vendor"),
        "simulated_primary_pick": simulated_pick.get("vendor"),
        "recommendation_changed": (
            original_pick.get("vendor")
            != simulated_pick.get("vendor")
        ),
        "original_recommendation": original_recommendation,
        "simulated_recommendation": simulated_recommendation,
        "disclaimer": (
            "Hypothetical simulation only. This does not modify "
            "the saved analysis, vendor eligibility, or final award decision. "
            "A revised vendor quotation must be uploaded and analyzed "
            "before an actual procurement decision."
        ),
    }

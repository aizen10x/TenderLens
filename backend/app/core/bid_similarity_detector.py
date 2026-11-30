
from __future__ import annotations

from difflib import SequenceMatcher
from itertools import combinations
from statistics import mean, pstdev
from typing import Any


def _normalise_text(value: Any) -> str:
    """Normalise text for comparison."""
    return " ".join(str(value or "").casefold().split())


def _to_float(value: Any) -> float | None:
    """Safely convert a value to a positive float."""
    try:
        number = float(value)
        if number > 0:
            return number
    except (TypeError, ValueError):
        pass

    return None


def _get_item_name(row: dict) -> str:
    return _normalise_text(
        row.get("item")
        or row.get("item_name")
        or row.get("description")
        or row.get("name")
    )


def _get_rate(row: dict) -> float | None:
    """Read a quotation rate from a row."""
    return _to_float(
        row.get("rate")
        if row.get("rate") is not None
        else row.get("unit_rate")
    )


def _is_comparable_row(row: dict) -> bool:
    """Ignore explicitly excluded quotation items."""
    status = _normalise_text(row.get("status"))

    if status and status not in {
        "included",
        "include",
        "yes",
    }:
        return False

    return True


def _sequence_similarity(
    first: list[str],
    second: list[str],
) -> float:
    """Compare the order of items shared by two vendors."""
    if not first or not second:
        return 0.0

    return SequenceMatcher(None, first, second).ratio()


def _compare_vendor_pair(
    vendor_a: str,
    rows_a: list[dict],
    vendor_b: str,
    rows_b: list[dict],
) -> dict:
    """Compare two vendors using common item names and quoted rates."""

    items_a = {
        _get_item_name(row): row
        for row in rows_a
        if _get_item_name(row) and _is_comparable_row(row)
    }

    items_b = {
        _get_item_name(row): row
        for row in rows_b
        if _get_item_name(row) and _is_comparable_row(row)
    }

    common_items = sorted(set(items_a) & set(items_b))

    rate_differences = []
    suspicious_price_matches = []

    for item_name in common_items:
        rate_a = _get_rate(items_a[item_name])
        rate_b = _get_rate(items_b[item_name])

        if rate_a is None or rate_b is None:
            continue

        average_rate = (rate_a + rate_b) / 2

        if average_rate <= 0:
            continue

        difference_percent = (
            abs(rate_a - rate_b) / average_rate
        ) * 100

        rate_differences.append(difference_percent)

        if difference_percent <= 1.0:
            suspicious_price_matches.append({
                "item": item_name,
                "vendor_a_rate": round(rate_a, 2),
                "vendor_b_rate": round(rate_b, 2),
                "difference_percent": round(
                    difference_percent, 2
                ),
            })

    order_a = [
        _get_item_name(row)
        for row in rows_a
        if _get_item_name(row) and _is_comparable_row(row)
    ]

    order_b = [
        _get_item_name(row)
        for row in rows_b
        if _get_item_name(row) and _is_comparable_row(row)
    ]

    order_similarity = _sequence_similarity(
        order_a,
        order_b,
    )

    average_price_difference = (
        mean(rate_differences)
        if rate_differences
        else None
    )

    price_difference_spread = (
        pstdev(rate_differences)
        if len(rate_differences) >= 2
        else None
    )

    indicators = []
    observations = []

    # Indicator 1: Multiple unusually close quoted rates.
    if len(suspicious_price_matches) >= 2:
        indicators.append({
            "type": "similar_pricing",
            "description": (
                "Multiple common items have quoted rates "
                "within 1% of each other."
            ),
            "evidence_count": len(suspicious_price_matches),
        })

    # Indicator 2: Repeated percentage differences.
    # A single consistent markup is not enough to flag a pair.
    repeated_difference_detected = (
        len(rate_differences) >= 4
        and price_difference_spread is not None
        and price_difference_spread <= 0.25
        and average_price_difference is not None
        and 0.5 <= average_price_difference <= 2.0
    )

    if repeated_difference_detected:
        indicators.append({
            "type": "repeated_price_difference",
            "description": (
                "At least four common items show a narrowly "
                "repeated percentage price difference. "
                "This pattern requires manual review."
            ),
            "evidence_count": len(rate_differences),
        })

    # Item ordering is informational only.
    # Vendors commonly follow the same original BOQ sequence.
    if len(common_items) >= 3 and order_similarity >= 0.95:
        observations.append({
            "type": "similar_item_order",
            "description": (
                "Vendors follow a highly similar item order. "
                "This is informational because both may follow "
                "the same original BOQ."
            ),
            "evidence_count": len(common_items),
        })

    return {
        "vendor_a": vendor_a,
        "vendor_b": vendor_b,
        "common_items_count": len(common_items),
        "average_price_difference_percent": (
            round(average_price_difference, 2)
            if average_price_difference is not None
            else None
        ),
        "price_difference_spread_percent": (
            round(price_difference_spread, 2)
            if price_difference_spread is not None
            else None
        ),
        "item_order_similarity_percent": round(
            order_similarity * 100, 2
        ),
        "similar_price_matches": suspicious_price_matches,
        "indicators": indicators,
        "observations": observations,
        "suspicious_pattern_found": bool(indicators),
    }


def detect_bid_similarity(
    vendor_data: dict[str, list[dict]],
) -> dict:
    """
    Compare vendor quotations and identify unusual similarities.

    This is a screening tool, not proof of collusion.
    """

    comparisons = []

    valid_vendors = {
        name: rows
        for name, rows in vendor_data.items()
        if isinstance(rows, list)
    }

    for (vendor_a, rows_a), (vendor_b, rows_b) in combinations(
        valid_vendors.items(), 2
    ):
        comparisons.append(
            _compare_vendor_pair(
                vendor_a,
                rows_a,
                vendor_b,
                rows_b,
            )
        )

    flagged_comparisons = [
        comparison
        for comparison in comparisons
        if comparison["suspicious_pattern_found"]
    ]

    return {
        "feature_name": "Bid Similarity Detector",
        "vendors_analyzed": len(valid_vendors),
        "vendor_pairs_compared": len(comparisons),
        "flagged_pairs_count": len(flagged_comparisons),
        "flagged_pairs": flagged_comparisons,
        "all_comparisons": comparisons,
        "disclaimer": (
            "These indicators identify unusual similarities only. "
            "They do not establish collusion or wrongdoing. "
            "All flagged patterns require human review."
        ),
    }

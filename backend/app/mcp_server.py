
import json
import math
from decimal import Decimal
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from backend.app.core.pipeline import run_usp1
from backend.app.core.ingest import load_tabular_file
from backend.app.core.scope_analysis import analyze_vendor_scope
from backend.app.core.spec_analysis import analyze_vendor_specifications
from backend.app.core.leveled_price import calculate_leveled_price
from backend.app.core.recommendation import recommend_vendor
from backend.app.core.fix_to_win import analyze_fix_to_win


mcp = FastMCP("TenderLens")


def make_json_safe(value: Any) -> Any:
    """Convert Python values into JSON-compatible values."""
    if isinstance(value, Decimal):
        if not value.is_finite():
            return None
        return float(value)

    if isinstance(value, Path):
        return str(value)

    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        return value

    if isinstance(value, dict):
        return {
            str(key): make_json_safe(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [make_json_safe(item) for item in value]

    return value


def load_json_object(value: str, field_name: str) -> dict:
    """Parse and validate a JSON object."""
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"{field_name} must contain valid JSON: {error}"
        )

    if not isinstance(parsed, dict):
        raise ValueError(f"{field_name} must be a JSON object.")

    return parsed


def load_input_file(file_path: str):
    """Validate and load a CSV or Excel input file."""
    if not isinstance(file_path, str) or not file_path.strip():
        raise ValueError("File path must be a non-empty string.")

    path = Path(file_path).expanduser()

    if path.suffix.lower() not in {".xlsx", ".xls", ".csv"}:
        raise ValueError("Only CSV and Excel files are supported.")

    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")

    if path.stat().st_size > 20 * 1024 * 1024:
        raise ValueError("File size must not exceed 20 MB.")

    rows = load_tabular_file(path)
    return path, rows


def success(data: Any) -> dict:
    return {
        "status": "SUCCESS",
        "data": make_json_safe(data),
    }


def failure(error: Exception) -> dict:
    return {
        "status": "ERROR",
        "error": str(error),
    }


@mcp.tool()
def analyze_bid(boq_file: str, vendor_files_json: str) -> dict:
    """Run complete TenderLens bid analysis.

    BOQ path and JSON mapping vendor names to quotation paths.
    Returns scope analysis, specification analysis, Leveled Price,
    risk-adjusted cost, recommendation and Fix-to-Win advice.
    """
    try:
        boq_path, _ = load_input_file(boq_file)
        vendor_files = load_json_object(
            vendor_files_json, "vendor_files_json"
        )

        if not vendor_files:
            raise ValueError(
                "At least one vendor quotation is required."
            )

        resolved_files = {}

        for vendor_name, file_path in vendor_files.items():
            if not isinstance(vendor_name, str) or not vendor_name.strip():
                raise ValueError(
                    "Vendor names must be non-empty strings."
                )

            path, _ = load_input_file(file_path)
            resolved_files[vendor_name] = path

        result = run_usp1(
            boq_file=boq_path,
            vendor_files=resolved_files,
        )
        return success(result)

    except Exception as error:
        return failure(error)


@mcp.tool()
def compare_scope(boq_file: str, quotation_file: str) -> dict:
    """Compare one vendor quotation against BOQ.

    Returns included, excluded, missing, partial and ambiguous items.
    """
    try:
        _, boq_items = load_input_file(boq_file)
        _, quotation_items = load_input_file(quotation_file)

        result = analyze_vendor_scope(boq_items, quotation_items)
        return success(result)

    except Exception as error:
        return failure(error)


@mcp.tool()
def check_specifications(boq_file: str, quotation_file: str) -> dict:
    """Compare required BOQ specifications with vendor offers.

    Returns specification classifications and vendor eligibility.
    """
    try:
        _, boq_items = load_input_file(boq_file)
        _, quotation_items = load_input_file(quotation_file)

        result = analyze_vendor_specifications(
            boq_items, quotation_items
        )
        return success(result)

    except Exception as error:
        return failure(error)


@mcp.tool()
def calculate_leveled_cost(
    quoted_total: float,
    adjustments_json: str = "[]",
) -> dict:
    """Calculate low, base and high Leveled Price.

    adjustments_json is a JSON array. Each adjustment can contain
    description, low, base, high and source. Missing costs remain
    unresolved and are never assumed to be zero.
    """
    try:
        adjustments = json.loads(adjustments_json)

        if not isinstance(adjustments, list):
            raise ValueError(
                "adjustments_json must be a JSON array."
            )

        if not all(isinstance(item, dict) for item in adjustments):
            raise ValueError(
                "Every adjustment must be a JSON object."
            )

        result = calculate_leveled_price(
            quoted_total=quoted_total,
            adjustments=adjustments,
        )
        return success(result)

    except Exception as error:
        return failure(error)


@mcp.tool(name="recommend_vendor")
def recommend_vendor_tool(vendors_json: str) -> dict:
    """Recommend a vendor using analyzed vendor results.

    vendors_json is a JSON object. Each vendor should include
    leveled_price, specification_analysis and scope_analysis.
    Returns primary pick, compliant alternates, rejected vendors,
    lead margin and clarification requirements.
    """
    try:
        vendors = load_json_object(vendors_json, "vendors_json")

        if not vendors:
            raise ValueError("At least one vendor is required.")

        if not all(isinstance(item, dict) for item in vendors.values()):
            raise ValueError(
                "Every vendor result must be a JSON object."
            )

        result = recommend_vendor(vendors)
        return success(result)

    except Exception as error:
        return failure(error)


@mcp.tool()
def fix_to_win_advisor(
    boq_file: str,
    vendors_json: str,
    vendor_rows_json: str,
    recommendation_json: str,
) -> dict:
    """Generate Fix-to-Win advice for vendors.

    Returns blockers, estimated fixes, break-even budgets,
    unresolved items and price-cut targets. Does not change
    technical eligibility or award decisions.
    """
    try:
        _, boq_items = load_input_file(boq_file)

        vendors = load_json_object(vendors_json, "vendors_json")
        vendor_rows = load_json_object(
            vendor_rows_json, "vendor_rows_json"
        )
        recommendation = load_json_object(
            recommendation_json, "recommendation_json"
        )

        if not vendors:
            raise ValueError("At least one vendor is required.")

        if not all(isinstance(item, dict) for item in vendors.values()):
            raise ValueError(
                "Every vendor result must be a JSON object."
            )

        if not all(isinstance(item, list) for item in vendor_rows.values()):
            raise ValueError(
                "Every vendor quotation must be a JSON array."
            )

        if not recommendation:
            raise ValueError("A recommendation result is required.")

        result = analyze_fix_to_win(
            boq_items=boq_items,
            vendors=vendors,
            vendor_rows=vendor_rows,
            recommendation=recommendation,
        )
        return success(result)

    except Exception as error:
        return failure(error)


if __name__ == "__main__":
    mcp.run(transport="stdio")

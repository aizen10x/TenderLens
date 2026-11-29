
from pathlib import Path
from typing import Any

import pandas as pd


SUPPORTED_EXTENSIONS = {".csv", ".xlsx", ".xls"}


class IngestionError(Exception):
    """Raised when a quotation or BOQ file cannot be read safely."""


def load_tabular_file(file_path: str | Path) -> list[dict[str, Any]]:
    """
    Read a CSV or Excel file and return its rows as dictionaries.
    Preserve source filename and original spreadsheet row number.
    """
    path = Path(file_path)

    if not path.exists():
        raise IngestionError(f"File not found: {path}")

    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise IngestionError(
            f"Unsupported file type: {path.suffix}"
        )

    try:
        if path.suffix.lower() == ".csv":
            dataframe = pd.read_csv(path, dtype=object)
        else:
            dataframe = pd.read_excel(path, dtype=object)

    except Exception as exc:
        raise IngestionError(
            f"Could not read file '{path.name}': {exc}"
        ) from exc

    if dataframe.empty:
        raise IngestionError(f"File '{path.name}' contains no data.")

    dataframe.columns = [
        str(column).strip().lower()
        for column in dataframe.columns
    ]

    if any(not column for column in dataframe.columns):
        raise IngestionError("File contains an empty column name.")

    if len(set(dataframe.columns)) != len(dataframe.columns):
        raise IngestionError("File contains duplicate column names.")

    dataframe = dataframe.astype(object).where(
        pd.notna(dataframe), None
    )

    records = []

    for index, row in dataframe.iterrows():
        record = row.to_dict()
        record["_source_file"] = path.name
        record["_source_row"] = int(index) + 2
        records.append(record)

    return records

"""Load and validate the monthly S&OP source extract.

Bad input must fail here, loudly, before any calculation runs. A briefing built on
silently-coerced data is worse than no briefing, because an executive cannot tell
the difference between a confident number and a wrong one.
"""

from __future__ import annotations

import csv
from pathlib import Path

SALES_COLUMNS = [
    "Shopify_M1",
    "Shopify_M2",
    "Shopify_M3",
    "Shopify_M4",
    "Amazon_M1",
    "Amazon_M2",
    "Amazon_M3",
    "Amazon_M4",
]

INTEGER_COLUMNS = SALES_COLUMNS + [
    "Stock_On_Hand",
    "Units_On_Order",
    "Order_Arrival_Months",
]

FLOAT_COLUMNS = ["Target_Months_Cover", "Retail_Price_USD"]

REQUIRED_COLUMNS = ["SKU"] + INTEGER_COLUMNS + FLOAT_COLUMNS


class DataValidationError(Exception):
    """Raised when the source extract cannot be trusted for analysis."""


def load_and_validate(csv_path: str | Path) -> list[dict]:
    """Read the CSV and return one typed dict per SKU.

    Raises DataValidationError listing every problem found, rather than stopping
    at the first one, so a data owner can fix the extract in a single pass.
    """
    path = Path(csv_path)
    if not path.exists():
        raise DataValidationError(f"Source data file not found: {path}")

    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        header = reader.fieldnames or []
        _check_columns(header)
        raw_rows = list(reader)

    if not raw_rows:
        raise DataValidationError(f"Source data file contains no rows: {path}")

    errors: list[str] = []
    rows: list[dict] = []
    seen_skus: set[str] = set()

    for line_no, raw in enumerate(raw_rows, start=2):  # line 1 is the header
        row, row_errors = _parse_row(raw, line_no)
        errors.extend(row_errors)
        if row is None:
            continue

        sku = row["SKU"]
        if sku in seen_skus:
            errors.append(f"line {line_no}: duplicate SKU '{sku}'")
        seen_skus.add(sku)
        rows.append(row)

    if errors:
        raise DataValidationError(
            "Source data failed validation:\n  - " + "\n  - ".join(errors)
        )

    return rows


def _check_columns(header: list[str]) -> None:
    missing = [column for column in REQUIRED_COLUMNS if column not in header]
    if missing:
        raise DataValidationError(
            "Source data is missing required column(s): " + ", ".join(missing)
        )


def _parse_row(raw: dict, line_no: int) -> tuple[dict | None, list[str]]:
    errors: list[str] = []

    sku = (raw.get("SKU") or "").strip()
    if not sku:
        errors.append(f"line {line_no}: SKU is missing or empty")
        return None, errors

    row: dict = {"SKU": sku}

    for column in INTEGER_COLUMNS:
        value, error = _parse_number(raw.get(column), column, sku, line_no, as_int=True)
        if error:
            errors.append(error)
        else:
            row[column] = value

    for column in FLOAT_COLUMNS:
        value, error = _parse_number(raw.get(column), column, sku, line_no, as_int=False)
        if error:
            errors.append(error)
        else:
            row[column] = value

    if errors:
        return None, errors

    # Business-range checks. Sales, stock, on-order and arrival months may be zero;
    # target cover and price may not, because both are divisors or multipliers that
    # would make the resulting metrics meaningless.
    for column in INTEGER_COLUMNS:
        if row[column] < 0:
            errors.append(
                f"line {line_no} ({sku}): '{column}' must be >= 0, got {row[column]}"
            )

    for column in FLOAT_COLUMNS:
        if row[column] <= 0:
            errors.append(
                f"line {line_no} ({sku}): '{column}' must be > 0, got {row[column]}"
            )

    if errors:
        return None, errors

    return row, errors


def _parse_number(
    raw_value: str | None, column: str, sku: str, line_no: int, *, as_int: bool
) -> tuple[float | int | None, str | None]:
    if raw_value is None or str(raw_value).strip() == "":
        return None, f"line {line_no} ({sku}): '{column}' is missing"
    try:
        if as_int:
            return int(str(raw_value).strip()), None
        return float(str(raw_value).strip()), None
    except ValueError:
        expected = "an integer" if as_int else "a number"
        return None, (
            f"line {line_no} ({sku}): '{column}' must be {expected}, got '{raw_value}'"
        )

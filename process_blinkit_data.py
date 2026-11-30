"""Blinkit Grocery Analytics - data cleaning (ETL) pipeline.

Reads the raw Kaggle CSVs (``blinkit_*.csv``) from an input directory, cleans
them, and writes cleaned, PascalCase-named CSVs to an output directory.

Usage:
    python process_blinkit_data.py [--input-dir RAW] [--output-dir CLEANED]

Defaults preserve the original behaviour: raw files are read from the current
directory and cleaned files are written next to them. Pass ``--output-dir`` to
keep cleaned output separate from the raw downloads.

Cleaning performed per file:
1. Strip carriage returns, newlines and surrounding whitespace from every
   text column.
2. Drop exact duplicate rows (count reported, never silently ignored).
3. Standardise date/datetime columns to ISO format; unparseable values become
   missing and are counted in the run summary.
4. Fill missing ``reasons_if_delayed`` in Delivery with ``'On Time'``.
5. Validate that every expected column is present before any transformation
   runs, so a renamed/missing column fails fast instead of mid-pipeline.
6. After all files are processed, check referential integrity (orphan order
   items, orders pointing at unknown customers, order items pointing at
   unknown products) and report the counts.

The run prints a per-file summary (rows in/out, duplicates removed, nulls
remaining) and exits non-zero if any file fails validation, so the pipeline
can be used in CI.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
log = logging.getLogger("blinkit_etl")

# (raw_filename, cleaned_filename)
FILES_MAP = {
    "blinkit_customers.csv": "Customers.csv",
    "blinkit_customer_feedback.csv": "Feedback.csv",
    "blinkit_delivery_performance.csv": "Delivery.csv",
    "blinkit_inventory.csv": "Inventory.csv",
    "blinkit_marketing_performance.csv": "Marketing.csv",
    "blinkit_orders.csv": "Orders.csv",
    "blinkit_order_items.csv": "OrderItems.csv",
    "blinkit_products.csv": "Products.csv",
}

# Expected columns for each cleaned file, taken from the committed CSVs.
REQUIRED_COLUMNS = {
    "Customers.csv": [
        "customer_id", "customer_name", "email", "phone", "address", "area",
        "pincode", "registration_date", "customer_segment", "total_orders",
        "avg_order_value",
    ],
    "Feedback.csv": [
        "feedback_id", "order_id", "customer_id", "rating", "feedback_text",
        "feedback_category", "sentiment", "feedback_date",
    ],
    "Delivery.csv": [
        "order_id", "delivery_partner_id", "promised_time", "actual_time",
        "delivery_time_minutes", "distance_km", "delivery_status",
        "reasons_if_delayed",
    ],
    "Inventory.csv": ["product_id", "date", "stock_received", "damaged_stock"],
    "Marketing.csv": [
        "campaign_id", "campaign_name", "date", "target_audience", "channel",
        "impressions", "clicks", "conversions", "spend", "revenue_generated",
        "roas",
    ],
    "Orders.csv": [
        "order_id", "customer_id", "order_date", "promised_delivery_time",
        "actual_delivery_time", "delivery_status", "order_total",
        "payment_method", "delivery_partner_id", "store_id",
    ],
    "OrderItems.csv": ["order_id", "product_id", "quantity", "unit_price"],
    "Products.csv": [
        "product_id", "product_name", "category", "brand", "price", "mrp",
        "margin_percentage", "shelf_life_days", "min_stock_level",
        "max_stock_level",
    ],
}

# Date columns per cleaned file: column -> explicit strptime format (None = infer).
DATE_COLUMNS = {
    "Customers.csv": {"registration_date": None},
    "Feedback.csv": {"feedback_date": None},
    "Inventory.csv": {"date": "%d-%m-%Y"},
    "Marketing.csv": {"date": None},
    "Orders.csv": {
        "order_date": None,
        "promised_delivery_time": None,
        "actual_delivery_time": None,
    },
}


def clean_text_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Strip CR/LF and surrounding whitespace from every text column.

    Missing values stay missing; non-text columns are untouched.
    """
    for col in df.select_dtypes(include=["object"]).columns:
        df[col] = df[col].apply(
            lambda x: str(x).replace("\n", " ").replace("\r", " ").strip()
            if pd.notnull(x)
            else x
        )
    return df


def standardize_dates(df: pd.DataFrame, date_columns: dict) -> dict:
    """Parse date columns to datetime; return {column: unparseable_count}."""
    unparseable = {}
    for col, fmt in date_columns.items():
        if col not in df.columns:
            continue
        before_missing = int(df[col].isna().sum())
        df[col] = pd.to_datetime(df[col], format=fmt, errors="coerce")
        unparseable[col] = int(df[col].isna().sum()) - before_missing
    return unparseable


def validate_frame(df: pd.DataFrame, required: list, name: str) -> None:
    """Fail fast if any expected column is missing from a raw file."""
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"{name}: missing expected column(s): {missing}")


def check_referential_integrity(frames: dict) -> dict:
    """Count orphan references across the cleaned tables.

    Returns a dict of check name -> orphan count. Pure reporting: it never
    raises, so a dirty dataset is surfaced in the summary instead of
    aborting the run.
    """
    issues = {}
    orders = frames.get("Orders.csv")
    items = frames.get("OrderItems.csv")
    products = frames.get("Products.csv")
    customers = frames.get("Customers.csv")

    if items is not None and orders is not None:
        issues["order_items_with_unknown_order"] = int(
            (~items["order_id"].isin(orders["order_id"])).sum()
        )
    if items is not None and products is not None:
        issues["order_items_with_unknown_product"] = int(
            (~items["product_id"].isin(products["product_id"])).sum()
        )
    if orders is not None and customers is not None:
        issues["orders_with_unknown_customer"] = int(
            (~orders["customer_id"].isin(customers["customer_id"])).sum()
        )
    return issues


def process_file(raw_path: Path, clean_name: str, output_dir: Path) -> dict:
    """Clean one raw CSV and write the cleaned file. Returns a summary dict."""
    log.info("Processing %s -> %s ...", raw_path.name, clean_name)
    df = pd.read_csv(raw_path)
    rows_in = len(df)

    validate_frame(df, REQUIRED_COLUMNS[clean_name], clean_name)

    df = clean_text_columns(df)

    duplicates = int(df.duplicated().sum())
    if duplicates:
        df = df.drop_duplicates().reset_index(drop=True)

    unparseable = standardize_dates(df, DATE_COLUMNS.get(clean_name, {}))

    if clean_name == "Delivery.csv":
        df["reasons_if_delayed"] = df["reasons_if_delayed"].fillna("On Time")

    out_path = output_dir / clean_name
    df.to_csv(out_path, index=False)

    summary = {
        "file": clean_name,
        "rows_in": rows_in,
        "rows_out": len(df),
        "duplicates_removed": duplicates,
        "unparseable_dates": unparseable,
        "nulls_remaining": {c: int(n) for c, n in df.isna().sum().items() if n},
    }
    log.info(
        "Saved %s: %d rows in, %d rows out, %d duplicates removed",
        clean_name, rows_in, len(df), duplicates,
    )
    return summary


def run_pipeline(input_dir: Path, output_dir: Path) -> tuple[list, dict]:
    """Run the full pipeline. Returns (per-file summaries, integrity issues).

    Raises ValueError if any present file fails validation. Files that are
    absent are skipped with a warning, as before.
    """
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    summaries: list = []
    frames: dict = {}
    for raw_file, clean_file in FILES_MAP.items():
        raw_path = input_dir / raw_file
        if not raw_path.exists():
            log.warning("Warning: %s not found. Skipping.", raw_file)
            continue
        summary = process_file(raw_path, clean_file, output_dir)
        summaries.append(summary)
        frames[clean_file] = pd.read_csv(output_dir / clean_file)

    integrity = check_referential_integrity(frames)
    for check, count in integrity.items():
        level = log.warning if count else log.info
        level("Integrity check %s: %d", check, count)

    return summaries, integrity


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Clean the raw Blinkit Kaggle CSVs into analysis-ready CSVs."
    )
    parser.add_argument(
        "--input-dir", type=Path, default=Path("."),
        help="Directory holding the raw blinkit_*.csv files (default: .)",
    )
    parser.add_argument(
        "--output-dir", type=Path, default=Path("."),
        help="Directory for cleaned CSVs (default: ., same as input)",
    )
    args = parser.parse_args(argv)

    log.info("Starting data preprocessing for Blinkit Grocery Analytics...")
    try:
        summaries, integrity = run_pipeline(args.input_dir, args.output_dir)
    except (ValueError, pd.errors.ParserError) as exc:
        log.error("Pipeline failed: %s", exc)
        return 1

    processed = len(summaries)
    skipped = len(FILES_MAP) - processed
    log.info(
        "Data preprocessing finished: %d file(s) processed, %d skipped, "
        "integrity orphans: %s",
        processed, skipped, integrity or "none",
    )
    if processed == 0:
        log.error("No raw files found in %s", args.input_dir)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Tests for process_blinkit_data.py.

Stdlib unittest only. Every test builds its own tiny fixture CSVs in a
temporary directory, so the suite runs without the real (multi-MB) data
files and without any network or database.
"""

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import process_blinkit_data as etl  # noqa: E402


def write_csv(path: Path, header: str, rows: list[str]) -> Path:
    path.write_text(header + "\n" + "\n".join(rows) + "\n", encoding="utf-8")
    return path


class TestCleanTextColumns(unittest.TestCase):
    def test_strips_newlines_carriage_returns_and_whitespace(self):
        df = pd.DataFrame({"a": ["  hello\r\nworld  ", "  pad  "], "b": [1, 2]})
        out = etl.clean_text_columns(df)
        # Each of \r and \n becomes one space (original behaviour preserved);
        # only the ends are stripped.
        self.assertEqual(list(out["a"]), ["hello  world", "pad"])
        self.assertEqual(list(out["b"]), [1, 2])  # non-text untouched

    def test_missing_values_stay_missing(self):
        df = pd.DataFrame({"a": [" x ", None]})
        out = etl.clean_text_columns(df)
        self.assertEqual(out["a"].iloc[0], "x")
        self.assertTrue(pd.isna(out["a"].iloc[1]))


class TestStandardizeDates(unittest.TestCase):
    def test_dd_mm_yyyy_format_and_unparseable_count(self):
        df = pd.DataFrame({"date": ["22-01-2025", "31-02-2025", "05-03-2025"]})
        bad = etl.standardize_dates(df, {"date": "%d-%m-%Y"})
        self.assertEqual(bad, {"date": 1})  # 31 Feb cannot exist
        self.assertEqual(str(df["date"].iloc[0])[:10], "2025-01-22")
        self.assertTrue(pd.isna(df["date"].iloc[1]))

    def test_iso_timestamps_parse(self):
        df = pd.DataFrame(
            {"order_date": ["2024-07-17 08:34:01", "not-a-date"]}
        )
        bad = etl.standardize_dates(df, {"order_date": None})
        self.assertEqual(bad, {"order_date": 1})
        self.assertEqual(str(df["order_date"].iloc[0])[:10], "2024-07-17")


class TestValidateFrame(unittest.TestCase):
    def test_missing_column_raises(self):
        df = pd.DataFrame({"order_id": [1]})
        with self.assertRaises(ValueError):
            etl.validate_frame(df, ["order_id", "customer_id"], "Orders.csv")

    def test_all_columns_present_passes(self):
        df = pd.DataFrame({"order_id": [1], "customer_id": [2]})
        etl.validate_frame(df, ["order_id", "customer_id"], "Orders.csv")


class TestReferentialIntegrity(unittest.TestCase):
    def test_finds_orphans(self):
        frames = {
            "Orders.csv": pd.DataFrame(
                {"order_id": [1, 2], "customer_id": [10, 99]}
            ),
            "OrderItems.csv": pd.DataFrame(
                {"order_id": [1, 3], "product_id": [5, 6]}
            ),
            "Products.csv": pd.DataFrame({"product_id": [5]}),
            "Customers.csv": pd.DataFrame({"customer_id": [10]}),
        }
        issues = etl.check_referential_integrity(frames)
        self.assertEqual(issues["order_items_with_unknown_order"], 1)
        self.assertEqual(issues["order_items_with_unknown_product"], 1)
        self.assertEqual(issues["orders_with_unknown_customer"], 1)

    def test_clean_data_reports_zero(self):
        frames = {
            "Orders.csv": pd.DataFrame(
                {"order_id": [1], "customer_id": [10]}
            ),
            "OrderItems.csv": pd.DataFrame(
                {"order_id": [1], "product_id": [5]}
            ),
            "Products.csv": pd.DataFrame({"product_id": [5]}),
            "Customers.csv": pd.DataFrame({"customer_id": [10]}),
        }
        self.assertEqual(
            etl.check_referential_integrity(frames),
            {
                "order_items_with_unknown_order": 0,
                "order_items_with_unknown_product": 0,
                "orders_with_unknown_customer": 0,
            },
        )


class TestProcessFile(unittest.TestCase):
    def test_delivery_fillna_and_duplicate_removal(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            raw = write_csv(
                tmp / "blinkit_delivery_performance.csv",
                "order_id,delivery_partner_id,promised_time,actual_time,"
                "delivery_time_minutes,distance_km,delivery_status,"
                "reasons_if_delayed",
                [
                    "1,101,2024-07-17 08:52:01,2024-07-17 08:47:01,13,2.5,"
                    "On Time,",
                    "1,101,2024-07-17 08:52:01,2024-07-17 08:47:01,13,2.5,"
                    "On Time,",  # exact duplicate
                    "2,102,2024-07-17 09:00:00,2024-07-17 09:20:00,20,3.1,"
                    "Delayed,Traffic",
                ],
            )
            summary = etl.process_file(raw, "Delivery.csv", tmp)
            self.assertEqual(summary["rows_in"], 3)
            self.assertEqual(summary["rows_out"], 2)
            self.assertEqual(summary["duplicates_removed"], 1)
            out = pd.read_csv(tmp / "Delivery.csv")
            self.assertEqual(
                list(out["reasons_if_delayed"]), ["On Time", "Traffic"]
            )

    def test_missing_column_fails_fast(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            raw = write_csv(
                tmp / "blinkit_orders.csv",
                "order_id,order_date",
                ["1,2024-07-17 08:34:01"],
            )
            with self.assertRaises(ValueError):
                etl.process_file(raw, "Orders.csv", tmp)


class TestEndToEndPipeline(unittest.TestCase):
    def test_all_eight_files_clean_end_to_end(self):
        import tempfile

        fixtures = {
            "blinkit_customers.csv": (
                "customer_id,customer_name,email,phone,address,area,pincode,"
                "registration_date,customer_segment,total_orders,"
                "avg_order_value",
                ["10,  Vikram  ,v@example.com,999,Somewhere,Area,500001,"
                 "2024-01-05,Regular,3,994.48"],
            ),
            "blinkit_orders.csv": (
                "order_id,customer_id,order_date,promised_delivery_time,"
                "actual_delivery_time,delivery_status,order_total,"
                "payment_method,delivery_partner_id,store_id",
                ["1,10,2024-07-17 08:34:01,2024-07-17 08:52:01,"
                 "2024-07-17 08:47:01,On Time,994.48,Cash,101,1"],
            ),
            "blinkit_order_items.csv": (
                "order_id,product_id,quantity,unit_price",
                ["1,5,2,497.24"],
            ),
            "blinkit_products.csv": (
                "product_id,product_name,category,brand,price,mrp,"
                "margin_percentage,shelf_life_days,min_stock_level,"
                "max_stock_level",
                ["5,Onions,Fruits & Vegetables,Brand,947.95,1263.93,25.0,3,"
                 "13,88"],
            ),
            "blinkit_delivery_performance.csv": (
                "order_id,delivery_partner_id,promised_time,actual_time,"
                "delivery_time_minutes,distance_km,delivery_status,"
                "reasons_if_delayed",
                ["1,101,2024-07-17 08:52:01,2024-07-17 08:47:01,13,2.5,"
                 "On Time,"],
            ),
            "blinkit_customer_feedback.csv": (
                "feedback_id,order_id,customer_id,rating,feedback_text,"
                "feedback_category,sentiment,feedback_date",
                ["1,1,10,5, Great ,Delivery,Positive,2024-07-17"],
            ),
            "blinkit_marketing_performance.csv": (
                "campaign_id,campaign_name,date,target_audience,channel,"
                "impressions,clicks,conversions,spend,revenue_generated,roas",
                ["1,Launch,2024-07-17,All,Google,1000,50,5,1000.00,2450.00,"
                 "2.45"],
            ),
            "blinkit_inventory.csv": (
                "product_id,date,stock_received,damaged_stock",
                ["5,17-07-2024,100,2"],
            ),
        }
        with tempfile.TemporaryDirectory() as tmp:
            raw_dir = Path(tmp) / "raw"
            out_dir = Path(tmp) / "cleaned"
            raw_dir.mkdir()
            for name, (header, rows) in fixtures.items():
                write_csv(raw_dir / name, header, rows)

            summaries, integrity = etl.run_pipeline(raw_dir, out_dir)
            self.assertEqual(len(summaries), 8)
            self.assertEqual(
                integrity,
                {
                    "order_items_with_unknown_order": 0,
                    "order_items_with_unknown_product": 0,
                    "orders_with_unknown_customer": 0,
                },
            )
            # Spot-check cleaning actually happened.
            customers = pd.read_csv(out_dir / "Customers.csv")
            self.assertEqual(customers["customer_name"].iloc[0], "Vikram")
            inventory = pd.read_csv(out_dir / "Inventory.csv")
            self.assertEqual(str(inventory["date"].iloc[0])[:10], "2024-07-17")
            delivery = pd.read_csv(out_dir / "Delivery.csv")
            self.assertEqual(delivery["reasons_if_delayed"].iloc[0], "On Time")
            self.assertEqual(etl.main(["--input-dir", str(raw_dir),
                                       "--output-dir", str(out_dir)]), 0)

    def test_empty_input_dir_exits_nonzero(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(
                etl.main(["--input-dir", tmp, "--output-dir", tmp]), 1
            )


if __name__ == "__main__":
    unittest.main()

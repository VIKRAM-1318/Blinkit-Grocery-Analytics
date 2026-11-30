"""Static checks for blinkit_queries.sql.

Stdlib only — no database server needed. Guards the invariants the SQL
rewrite introduced: all 8 tables defined, foreign keys present, indexes on
join/filter columns, divide-by-zero guards, and no credential-like strings.
"""

import re
import unittest
from pathlib import Path

SQL_PATH = Path(__file__).resolve().parent.parent / "blinkit_queries.sql"
SQL = SQL_PATH.read_text(encoding="utf-8")

TABLES = [
    "products", "customers", "orders", "order_items",
    "delivery_performance", "customer_feedback",
    "marketing_performance", "inventory",
]


class TestSqlStructure(unittest.TestCase):
    def test_all_eight_tables_created(self):
        for table in TABLES:
            self.assertRegex(
                SQL, rf"CREATE TABLE IF NOT EXISTS {table}\s*\(",
                f"missing CREATE TABLE for {table}",
            )

    def test_foreign_keys_present(self):
        for fk in [
            "fk_orders_customer",
            "fk_order_items_order",
            "fk_order_items_product",
            "fk_delivery_order",
            "fk_feedback_order",
            "fk_feedback_customer",
            "fk_inventory_product",
        ]:
            self.assertIn(fk, SQL)

    def test_indexes_on_join_and_filter_columns(self):
        for idx in [
            "idx_orders_customer_id",
            "idx_orders_order_date",
            "idx_order_items_product_id",
            "idx_feedback_order_id",
            "idx_marketing_channel",
        ]:
            self.assertIn(idx, SQL)

    def test_divide_by_zero_guards(self):
        # ROAS and damage-rate divisions must be NULLIF-guarded.
        self.assertIn("NULLIF(SUM(spend), 0)", SQL)
        self.assertIn("NULLIF(SUM(inv.stock_received), 0)", SQL)

    def test_sentiment_uses_cte_not_scalar_subquery(self):
        self.assertIn("WITH feedback_totals AS", SQL)

    def test_balanced_parentheses(self):
        self.assertEqual(SQL.count("("), SQL.count(")"))

    def test_all_statements_terminated(self):
        body = re.sub(r"--[^\n]*", "", SQL)  # strip line comments
        body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
        statements = [s.strip() for s in body.split(";")]
        non_empty = [s for s in statements if s]
        # Every statement except the trailing empty split must end with ';',
        # which split() already guarantees if no stray text follows the last ';'.
        self.assertTrue(body.rstrip().endswith(";"))
        self.assertGreaterEqual(len(non_empty), 20)

    def test_no_hardcoded_secrets(self):
        secretish = re.compile(
            r"(?i)(password|passwd|api[_-]?key|secret|token)\s*=\s*['\"][^'\"]+['\"]"
        )
        self.assertIsNone(secretish.search(SQL))

    def test_original_kpi_queries_preserved(self):
        for marker in [
            "Total_Revenue",
            "Total_Orders",
            "Total_Customers",
            "Avg_Order_Value",
            "Avg_Delivery_Time_Minutes",
            "On_Time_Delivery_Rate",
            "Category_Revenue",
            "Store_Revenue",
            "Feedback_Count",
            "Average_ROAS",
            "Damage_Rate_Percentage",
        ]:
            self.assertIn(marker, SQL)


if __name__ == "__main__":
    unittest.main()

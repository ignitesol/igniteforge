import unittest

from orderdesk import api, db, export

CLERK = {"name": "casey", "role": "clerk"}
MANAGER = {"name": "morgan", "role": "manager"}
LINE = {"sku": "PEN-01", "description": "Blue pen", "quantity": 10, "unit_price_cents": 150}


class OrderDeskTests(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect()
        self.customer = db.add_customer(self.conn, "Acme", "buyer@acme.test", 50_000)

    def test_create_order_totals_lines(self):
        status, body = api.create_order(
            {"user": CLERK, "body": {"customer_id": self.customer, "lines": [LINE, LINE]}},
            self.conn,
        )
        self.assertEqual(status, 201)
        _, order = api.get_order({"user": CLERK}, self.conn, body["id"])
        self.assertEqual(order["total_cents"], 3000)
        self.assertEqual(len(order["lines"]), 2)

    def test_credit_limit_is_not_enforced_today(self):
        big = dict(LINE, quantity=10_000)
        status, _ = api.create_order(
            {"user": CLERK, "body": {"customer_id": self.customer, "lines": [big]}}, self.conn
        )
        self.assertEqual(status, 201)

    def test_requires_sign_in_and_role(self):
        self.assertEqual(api.list_orders({}, self.conn)[0], 401)
        query = {"year": "2026", "month": "1"}
        self.assertEqual(api.monthly_report({"user": CLERK, "query": query}, self.conn)[0], 403)

    def test_monthly_report_rows(self):
        db.insert_order(self.conn, self.customer, [LINE], "casey", "2026-01-15")
        status, body = api.monthly_report(
            {"user": MANAGER, "query": {"year": "2026", "month": "1"}}, self.conn
        )
        self.assertEqual(status, 200)
        self.assertIn("Order,Customer,Order Date,Status,Total", body["csv"])
        self.assertIn("Acme,2026-01-15,open,15.00", body["csv"])

    def test_empty_month_returns_no_file(self):
        status, body = api.monthly_report(
            {"user": MANAGER, "query": {"year": "2026", "month": "2"}}, self.conn
        )
        self.assertEqual((status, body), (204, None))

    def test_report_silently_caps_rows(self):
        self.assertEqual(export.EXPORT_ROW_LIMIT, 5000)


if __name__ == "__main__":
    unittest.main()

"""Request handlers. Each takes a request dict and returns (status, body)."""

from . import db, export
from .auth import require_role


@require_role("clerk")
def list_orders(request, conn):
    customer_id = request.get("query", {}).get("customer_id")
    return 200, {"orders": db.list_orders(conn, customer_id)}


@require_role("clerk")
def create_order(request, conn):
    body = request.get("body", {})
    lines = body.get("lines") or []
    if not lines:
        return 400, {"error": "an order needs at least one line"}
    for line in lines:
        if line.get("quantity", 0) <= 0:
            return 400, {"error": "quantity must be positive"}
    customer = conn.execute(
        "SELECT id FROM customers WHERE id = ?", (body.get("customer_id"),)
    ).fetchone()
    if customer is None:
        return 404, {"error": "customer not found"}
    order_id = db.insert_order(conn, customer["id"], lines, request["user"]["name"])
    conn.commit()
    return 201, {"id": order_id}


@require_role("clerk")
def get_order(request, conn, order_id):
    row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if row is None:
        return 404, {"error": "order not found"}
    order = dict(row)
    order["lines"] = db.get_order_lines(conn, order_id)
    return 200, order


@require_role("manager")
def monthly_report(request, conn):
    query = request.get("query", {})
    csv_text = export.monthly_orders_csv(conn, int(query["year"]), int(query["month"]))
    if csv_text is None:
        return 204, None
    return 200, {"filename": f"orders-{query['year']}-{query['month']}.csv", "csv": csv_text}


ROUTES = {
    ("GET", "/orders"): list_orders,
    ("POST", "/orders"): create_order,
    ("GET", "/orders/<id>"): get_order,
    ("GET", "/reports/monthly-orders"): monthly_report,
}

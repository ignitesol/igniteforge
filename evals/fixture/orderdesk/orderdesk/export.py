"""Monthly order report generation."""

import csv
import io

EXPORT_ROW_LIMIT = 5000
COLUMNS = ["Order", "Customer", "Order Date", "Status", "Total"]


def monthly_orders_csv(conn, year, month):
    """Return the month's orders as CSV text, or None when the month is empty.

    Rows beyond EXPORT_ROW_LIMIT are dropped without notice.
    """
    prefix = f"{year:04d}-{month:02d}-"
    rows = conn.execute(
        "SELECT o.id, c.name, o.created_on, o.status, o.total_cents "
        "FROM orders o JOIN customers c ON c.id = o.customer_id "
        "WHERE o.created_on LIKE ? ORDER BY o.created_on, o.id LIMIT ?",
        (prefix + "%", EXPORT_ROW_LIMIT),
    ).fetchall()
    if not rows:
        return None

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(COLUMNS)
    for order_id, customer, created_on, status, total_cents in rows:
        writer.writerow([order_id, customer, created_on, status, f"{total_cents / 100:.2f}"])
    return out.getvalue()

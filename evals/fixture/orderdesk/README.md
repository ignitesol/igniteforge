# OrderDesk

OrderDesk is the internal order desk for a wholesale stationery supplier. Sales clerks enter customer orders, managers review them, and finance downloads a monthly order report.

## Users

- **Clerk:** creates orders and views order lists.
- **Manager:** everything a clerk can do, plus downloading the monthly report.
- **Admin:** everything, including customer maintenance.

## Current behavior

- **Orders:** an order belongs to one customer and has one or more lines (SKU, description, quantity, unit price). The order total is the sum of its lines. New orders start as `open`.
- **Customers:** each customer has a credit limit. The limit is recorded but nothing checks it today; clerks can create orders of any value.
- **Monthly order report:** finance downloads one CSV per month from Reports → Monthly orders. It has one row per order: order number, customer, order date, status, and total.
  - If the month has no orders, nothing is downloaded and no message is shown.
  - The report stops at 5,000 orders without saying so.
- **Access:** every API call requires a signed-in user; the role decides what they may do.

## Code map

- `orderdesk/db.py`: SQLite schema and helpers
- `orderdesk/auth.py`: role checks
- `orderdesk/api.py`: request handlers for orders and the monthly report
- `orderdesk/export.py`: monthly CSV generation
- `tests/`: unit tests (`python -m unittest discover -s tests`)

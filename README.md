# JPMS — Expiry & Stock Shortage Module

This is the shared J.O.W.E.H Pharmacy Management System Flask application.
It uses one SQLite database and the shared `medicines`, `stock_batches`, `users`,
and `sales` tables.

## Setup

```bat
cd c:\Users\leo\Desktop\PHARMACY\H.O.J-PHARMACY
py -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
copy .env.example .env
python app.py
```

Open `http://127.0.0.1:5000/`, `/dashboard/`, and `/expiry`.

## Database contract

The module expects:

- `medicines(id, name, category, minimum_stock)`
- `stock_batches(id, medicine_id, batch_number, quantity, expiry_date)`
- `users(id, username, password_hash, role)`
- `sales(id, sold_at, total_amount)`
- `sale_items(id, sale_id, medicine_id, quantity, unit_price)`
- `expiry_date` stored as ISO `YYYY-MM-DD`
- `quantity` is an integer available in that batch

Do not create or replace the team database. Set `DATABASE_PATH` in `.env` to the shared database path.

## Sale integration

Inventory sales must call `is_batch_available(expiry_date, quantity)` before decrementing stock. Batch quantities with an expiry date before today must be excluded from available stock. Inventory code must use a quantity aggregate that excludes expired batches, matching `get_inventory_alerts`.

## Team interface needed

Inventory member:
- provide medicine and batch CRUD
- share `medicines` and `stock_batches` table IDs
- on checkout, use `is_batch_available()` or equivalent FIFO logic and decrement only non-expired batch quantity
- expose/implement dashboard summary route expected to coexist with `/`

Dashboard member:
- include this module's summary counts or link to `/expiry`
- preserve this module's routes and templates when changing the shared layout

The shared app owner:
- register `app.register_blueprint(expiry_bp)`
- use the shared app and database only
- ensure team route names do not conflict

## Email

Copy `.env.example` to `.env`. Configure a Mailtrap or other sandbox SMTP account using environment variables. Never commit credentials.

Call `send_inventory_alerts(summary)` from a scheduled or manual admin action. The function remains silent and safely reports disabled state when `EMAIL_ENABLED=false`.

## Tests

```bat
python -m pip install -r requirements.txt
pytest -q
```

## Git workflow

```bat
git switch -c feature/expiry-alerts
git add .
git diff --cached
git commit -m "Add expiry and stock shortage alerts"
git push -u origin feature/expiry-alerts
```

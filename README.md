# JPMS — H.O.J Pharmacy Management System

This repository is a Flask/SQLite pharmacy management application. The inventory module is designed to integrate with other team modules instead of creating a second Flask application or database.

## Features

- Add and edit medicines
- Search by medicine name or code
- Filter medicines by category
- Batch-level quantities and expiry tracking
- Manufacture date, expiry date, unit cost, selling price, supplier, and storage location
- Low-stock threshold status
- Expired batches excluded from reusable available stock and sales helpers
- Duplicate medicine-code protection
- Server-side validation and database constraints

## Project Structure

```text
app.py
models/medicine.py
routes/inventory.py
templates/
static/css/style.css
tests/test_inventory.py
```

## Shared Flask Interface

The application factory is `create_app(test_config=None)` in `app.py`, using `app.db` through the shared SQLAlchemy instance. The inventory blueprint is registered as `inventory_bp` at `/inventory`.

Reusable functions in `models/medicine.py`:

- `get_medicine_by_code(code)`
- `get_medicine_by_id(medicine_id)`
- `search_medicines(query="", category="")`
- `get_available_batch_stock(medicine_id)` — excludes expired batches
- `get_nonexpired_batches(medicine_id)` — FEFO sellable batch order

Other modules may use these helpers and must never directly sell expired batches.

## Installation

Requires Python 3.10+.

```powershell
cd C:\Users\Admin\Desktop\PHARMACY
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000/inventory/`.

## Testing

```powershell
pytest -q
```

The tests use an in-memory SQLite database and cover medicine creation, validation, duplicate codes, search/filter, and expired stock exclusion.

## Team Integration Instructions

Create and push inventory work on a feature branch:

```powershell
cd C:\Users\Admin\Desktop\PHARMACY
git checkout -b feature/inventory
git add app.py requirements.txt README.md models routes templates static tests
git commit -m "Add medicine inventory module"
git push -u origin feature/inventory
```

If team members have already pushed shared files, pull and integrate before pushing:

```powershell
git fetch origin
git pull --rebase origin main
git checkout -b feature/inventory
git add ...
git commit -m "Add medicine inventory module"
git push -u origin feature/inventory
```

Resolve any merge conflicts manually. Do not discard or overwrite files owned by other members.

import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path


def get_database_path(app):
    path = app.config["DATABASE_PATH"]
    db_path = Path(path)
    if not db_path.is_absolute():
        db_path = Path(app.root_path) / db_path
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return str(db_path)


def get_db(app):
    connection = sqlite3.connect(get_database_path(app))
    connection.row_factory = sqlite3.Row
    return connection


def init_db(app):
    db = get_db(app)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS medicines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT,
            minimum_stock INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS stock_batches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            medicine_id INTEGER NOT NULL,
            batch_number TEXT NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 0,
            expiry_date TEXT NOT NULL,
            FOREIGN KEY (medicine_id) REFERENCES medicines(id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS suppliers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            contact_person TEXT NOT NULL,
            phone TEXT NOT NULL,
            email TEXT NOT NULL,
            address TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS stock_receipts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            supplier_id INTEGER NOT NULL,
            medicine_id INTEGER NOT NULL,
            batch_id INTEGER NOT NULL,
            batch_number TEXT NOT NULL,
            quantity_received INTEGER NOT NULL CHECK (quantity_received > 0),
            expiry_date TEXT NOT NULL,
            purchase_cost TEXT NOT NULL,
            date_received TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (supplier_id) REFERENCES suppliers(id),
            FOREIGN KEY (medicine_id) REFERENCES medicines(id),
            FOREIGN KEY (batch_id) REFERENCES stock_batches(id)
        );

        CREATE TABLE IF NOT EXISTS stock_adjustments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            medicine_id INTEGER NOT NULL,
            batch_id INTEGER NOT NULL,
            quantity_change INTEGER NOT NULL CHECK (quantity_change != 0),
            reason TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (medicine_id) REFERENCES medicines(id),
            FOREIGN KEY (batch_id) REFERENCES stock_batches(id)
        );
    """)
    db.commit()
    db.close()


def get_inventory_alerts(app, warning_days=30, search="", status="all"):
    today = date.today()
    warning_limit = today + timedelta(days=int(warning_days))
    db = get_db(app)

    medicine_rows = db.execute("""
        SELECT m.id, m.name, m.category, m.minimum_stock,
               COALESCE(SUM(CASE WHEN sb.expiry_date >= ? THEN sb.quantity ELSE 0 END), 0)
                   AS available_quantity
        FROM medicines m
        LEFT JOIN stock_batches sb ON sb.medicine_id = m.id
        GROUP BY m.id, m.name, m.category, m.minimum_stock
        ORDER BY m.name
    """, (today.isoformat(),)).fetchall()

    batch_rows = db.execute("""
        SELECT sb.id, sb.batch_number, sb.quantity, sb.expiry_date,
               m.id AS medicine_id, m.name AS medicine_name,
               m.category, m.minimum_stock
        FROM stock_batches sb
        JOIN medicines m ON m.id = sb.medicine_id
        ORDER BY sb.expiry_date, m.name, sb.batch_number
    """).fetchall()

    expired_batches = []
    near_expiry_batches = []
    for row in batch_rows:
        expiry = date.fromisoformat(row["expiry_date"])
        item = dict(row)
        item["days_to_expiry"] = (expiry - today).days
        if expiry < today:
            expired_batches.append(item)
        elif expiry <= warning_limit:
            near_expiry_batches.append(item)

    low_stock = []
    out_of_stock = []
    for row in medicine_rows:
        item = dict(row)
        if item["available_quantity"] <= 0:
            out_of_stock.append(item)
        elif item["available_quantity"] < item["minimum_stock"]:
            low_stock.append(item)

    search = search.strip().lower()

    def matches(item):
        if not search:
            return True
        searchable = " ".join(str(value or "") for value in item.values()).lower()
        return search in searchable

    expired_batches = [item for item in expired_batches if matches(item)]
    near_expiry_batches = [item for item in near_expiry_batches if matches(item)]
    low_stock = [item for item in low_stock if matches(item)]
    out_of_stock = [item for item in out_of_stock if matches(item)]

    if status != "all":
        allowed = {
            "expired": expired_batches,
            "near-expiry": near_expiry_batches,
            "low-stock": low_stock,
            "out-of-stock": out_of_stock,
        }
        result = allowed.get(status, [])
        expired_batches = result if status == "expired" else []
        near_expiry_batches = result if status == "near-expiry" else []
        low_stock = result if status == "low-stock" else []
        out_of_stock = result if status == "out-of-stock" else []

    db.close()
    return {
        "expired_batches": expired_batches,
        "near_expiry_batches": near_expiry_batches,
        "low_stock": low_stock,
        "out_of_stock": out_of_stock,
        "today": today,
        "warning_limit": warning_limit,
    }


def is_batch_available(expiry_date, quantity=0):
    """Return False for expired/zero stock; use this before a sale."""
    if quantity <= 0:
        return False
    expiry = date.fromisoformat(str(expiry_date)) if isinstance(expiry_date, str) else expiry_date
    return expiry >= date.today()

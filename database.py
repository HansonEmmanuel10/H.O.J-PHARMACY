import sqlite3
from pathlib import Path

from flask import current_app, g


def get_db(app=None):
    """Return a request-scoped SQLite connection as dict-like rows."""
    from flask import current_app

    application = app or current_app

    if "db" not in g:
        configured_path = application.config.get("DATABASE_PATH") or application.config.get("DATABASE")
        if configured_path is None:
            configured_path = str(Path(application.root_path) / "instance" / "pharmacy.db")
        database_path = Path(configured_path)
        if not database_path.is_absolute():
            database_path = Path(application.root_path) / database_path
        database_path.parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(database_path)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(app):
    """Create the agreed shared tables if the team has not defined them yet."""
    conn = get_db(app)
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'staff'
        );

        CREATE TABLE IF NOT EXISTS suppliers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT,
            email TEXT
        );

        CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sold_at TEXT NOT NULL,
            total_amount REAL NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS sale_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sale_id INTEGER NOT NULL,
            medicine_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            FOREIGN KEY (sale_id) REFERENCES sales(id) ON DELETE CASCADE,
            FOREIGN KEY (medicine_id) REFERENCES medicines(id)
        );
        """
    )
    conn.commit()


def seed_demo_data(app):
    """Optional development seed: adds no duplicate rows to an empty database."""
    conn = get_db(app)
    if conn.execute("SELECT COUNT(*) FROM medicines").fetchone()[0] != 0:
        return

    conn.execute(
        "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
        ("admin", "SET_BELOW_VIA_ENV", "admin"),
    )
    conn.commit()

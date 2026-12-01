from datetime import date, timedelta
import sqlite3
import pytest

from app import create_app


@pytest.fixture()
def app(tmp_path):
    application = create_app({
        "TESTING": True,
        "DATABASE_PATH": str(tmp_path / "test.db"),
        "EXPIRY_WARNING_DAYS": 30,
    })
    yield application


def test_supplier_registration(app):
    response = app.test_client().post("/suppliers/new", data={
        "name": "Medi Supply", "contact_person": "Ama Mensah",
        "phone": "0241234567", "email": "ama@example.com", "address": "Accra",
    })
    assert response.status_code == 302
    db = sqlite3.connect(app.config["DATABASE_PATH"])
    db.row_factory = sqlite3.Row
    supplier = db.execute("SELECT * FROM suppliers WHERE name=?", ("Medi Supply",)).fetchone()
    db.close()
    assert supplier is not None
    assert supplier["email"] == "ama@example.com"


def seed_medicine(app, name="Paracetamol"):
    db = sqlite3.connect(app.config["DATABASE_PATH"])
    cursor = db.execute("INSERT INTO medicines(name, minimum_stock) VALUES (?, ?)", (name, 10))
    medicine_id = cursor.lastrowid
    db.commit()
    db.close()
    return medicine_id


def seed_supplier(app):
    db = sqlite3.connect(app.config["DATABASE_PATH"])
    cursor = db.execute("""
        INSERT INTO suppliers(name, contact_person, phone, email, address)
        VALUES (?, ?, ?, ?, ?)
    """, ("Health Supply", "Joe", "0201234567", "joe@example.com", "Kumasi"))
    supplier_id = cursor.lastrowid
    db.commit()
    db.close()
    return supplier_id


def test_stock_receipt_updates_existing_batch(app):
    medicine_id = seed_medicine(app)
    supplier_id = seed_supplier(app)
    db = sqlite3.connect(app.config["DATABASE_PATH"])
    db.execute("INSERT INTO stock_batches(medicine_id,batch_number,quantity,expiry_date) VALUES (?, ?, ?, ?)",
               (medicine_id, "B-100", 5, (date.today() + timedelta(days=365)).isoformat()))
    db.commit()
    db.close()

    response = app.test_client().post("/suppliers/receipts/new", data={
        "supplier_id": supplier_id, "medicine_id": medicine_id,
        "quantity_received": "10", "batch_number": "B-100",
        "expiry_date": (date.today() + timedelta(days=400)).isoformat(),
        "purchase_cost": "25.50", "date_received": date.today().isoformat(),
    })
    assert response.status_code == 302
    db = sqlite3.connect(app.config["DATABASE_PATH"])
    quantity = db.execute("SELECT quantity FROM stock_batches WHERE batch_number='B-100'").fetchone()[0]
    db.close()
    assert quantity == 15


def test_receipt_is_recorded_in_history(app):
    medicine_id = seed_medicine(app, "Amoxicillin")
    supplier_id = seed_supplier(app)
    response = app.test_client().post("/suppliers/receipts/new", data={
        "supplier_id": supplier_id, "medicine_id": medicine_id,
        "quantity_received": "8", "batch_number": "AMX-2026",
        "expiry_date": (date.today() + timedelta(days=300)).isoformat(),
        "purchase_cost": "40.00", "date_received": date.today().isoformat(),
    })
    assert response.status_code == 302
    db = sqlite3.connect(app.config["DATABASE_PATH"])
    db.row_factory = sqlite3.Row
    receipt = db.execute("SELECT * FROM stock_receipts").fetchone()
    db.close()
    assert receipt is not None
    assert receipt["batch_number"] == "AMX-2026"


def test_negative_stock_adjustment_is_blocked(app):
    medicine_id = seed_medicine(app)
    supplier_id = seed_supplier(app)
    db = sqlite3.connect(app.config["DATABASE_PATH"])
    batch = db.execute("INSERT INTO stock_batches(medicine_id,batch_number,quantity,expiry_date) VALUES (?, ?, ?, ?)",
                       (medicine_id, "N-1", 2, (date.today() + timedelta(days=100)).isoformat()))
    batch_id = batch.lastrowid
    db.commit()
    db.close()

    response = app.test_client().post("/suppliers/adjustments", data={
        "batch_id": batch_id, "quantity_change": "-5", "reason": "Damaged goods",
    })
    assert response.status_code == 302
    db = sqlite3.connect(app.config["DATABASE_PATH"])
    quantity = db.execute("SELECT quantity FROM stock_batches WHERE id=?", (batch_id,)).fetchone()[0]
    adjustment_count = db.execute("SELECT COUNT(*) FROM stock_adjustments").fetchone()[0]
    db.close()
    assert quantity == 2
    assert adjustment_count == 0

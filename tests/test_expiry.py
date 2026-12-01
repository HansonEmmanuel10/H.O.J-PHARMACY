from datetime import date, timedelta
import sqlite3
import pytest

from app import create_app


@pytest.fixture()
def app(tmp_path):
    app = create_app({
        "TESTING": True,
        "DATABASE_PATH": str(tmp_path / "test.db"),
        "EXPIRY_WARNING_DAYS": 30,
    })
    yield app


def seed(app, medicine_name, batch, quantity, expiry, minimum=10):
    db = sqlite3.connect(app.config["DATABASE_PATH"])
    cursor = db.execute("INSERT INTO medicines(name, minimum_stock) VALUES (?, ?)", (medicine_name, minimum))
    medicine_id = cursor.lastrowid
    db.execute("INSERT INTO stock_batches(medicine_id, batch_number, quantity, expiry_date) VALUES (?, ?, ?, ?)",
               (medicine_id, batch, quantity, expiry.isoformat()))
    db.commit()
    db.close()


def test_expired_batch_is_detected(app):
    seed(app, "Expired Medicine", "EXP-1", 20, date.today() - timedelta(days=1))
    client = app.test_client()
    response = client.get("/expiry")
    assert response.status_code == 200
    assert b"Expired Medicine" in response.data


def test_near_expiry_batch_within_configurable_period(app):
    seed(app, "Near Medicine", "NEAR-1", 15, date.today() + timedelta(days=20))
    response = app.test_client().get("/expiry?days=30")
    assert response.status_code == 200
    assert b"Near Medicine" in response.data


def test_low_stock_medicine_below_minimum(app):
    seed(app, "Low Medicine", "LOW-1", 4, date.today() + timedelta(days=120), minimum=10)
    response = app.test_client().get("/expiry")
    assert response.status_code == 200
    assert b"Low Medicine" in response.data


def test_out_of_stock_medicine(app):
    seed(app, "Empty Medicine", "EMPTY-1", 0, date.today() + timedelta(days=120), minimum=10)
    response = app.test_client().get("/expiry")
    assert response.status_code == 200
    assert b"Empty Medicine" in response.data


def test_expired_stock_is_not_available_for_sale(app):
    from models import is_batch_available
    assert not is_batch_available(date.today() - timedelta(days=1), 20)
    assert not is_batch_available(date.today(), 0)
    assert is_batch_available(date.today(), 5)

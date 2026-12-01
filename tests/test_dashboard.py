from datetime import date

import pytest

from app import create_app
from database import get_db
from routes.dashboard import get_dashboard_metrics


@pytest.fixture
def app(tmp_path):
    test_app = create_app({
        "TESTING": True,
        "DATABASE_PATH": str(tmp_path / "test.sqlite3"),
        "SECRET_KEY": "test-only",
    })
    with test_app.app_context():
        db = get_db(test_app)
        db.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
            ("tester", "unused", "admin"),
        )
        db.commit()
    return test_app


@pytest.fixture
def client(app):
    return app.test_client()


def seed_medicines(db):
    db.executemany(
        """
        INSERT INTO medicines
        (name, category, minimum_stock)
        VALUES (?, ?, ?)
        """,
        [
            ("Paracetamol", "Analgesic", 20),
            ("Amoxicillin", "Antibiotic", 10),
            ("ORS", "Hydration", 5),
            ("Expired Cough Syrup", "Cough", 10),
        ],
    )
    db.executemany(
        """
        INSERT INTO stock_batches
        (medicine_id, batch_number, quantity, expiry_date)
        VALUES (?, ?, ?, ?)
        """,
        [
            (1, "P-001", 100, "2027-12-31"),
            (2, "A-001", 8, "2027-03-15"),
            (4, "C-001", 15, "2025-01-01"),
        ],
    )
    db.execute(
        "INSERT INTO sales (sold_at, total_amount) VALUES (?, ?)",
        (date.today().isoformat() + " 10:30:00", 65.50),
    )
    db.commit()


def test_dashboard_metrics_are_calculated_from_database(app):
    with app.app_context():
        db = get_db(app)
        seed_medicines(db)
        metrics = get_dashboard_metrics(db, today=date(2026, 12, 1))

        assert metrics["total_medicines"] == 4
        assert metrics["total_stock_units"] == 108
        assert metrics["low_stock_medicines"] == 1
        assert metrics["out_of_stock_medicines"] == 2
        assert metrics["expired_medicines"] == 1
        assert metrics["near_expiry_medicines"] == 0
        assert metrics["todays_sales"] == 65.50


def test_near_expiry_uses_inclusive_30_day_window(app):
    with app.app_context():
        db = get_db(app)
        db.execute(
            """
            INSERT INTO medicines (name, category, minimum_stock)
            VALUES (?, ?, ?)
            """,
            ("Near expiry test", "Test", 5),
        )
        medicine_id = db.execute(
            "SELECT id FROM medicines WHERE name = ?", ("Near expiry test",)
        ).fetchone()["id"]
        db.execute(
            """
            INSERT INTO stock_batches
            (medicine_id, batch_number, quantity, expiry_date)
            VALUES (?, ?, ?, ?)
            """,
            (medicine_id, "N-001", 20, "2026-12-31"),
        )
        db.commit()
        metrics = get_dashboard_metrics(db, today=date(2026, 12, 1), near_expiry_days=30)
        assert metrics["near_expiry_medicines"] == 1


def test_dashboard_redirects_unauthenticated_user(app, client):
    response = client.get("/dashboard/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_dashboard_route_is_accessible_to_authenticated_user(app, client):
    with client.session_transaction() as session:
        session["user_id"] = 1
        session["username"] = "tester"
        session["role"] = "admin"

    response = client.get("/dashboard/")
    assert response.status_code == 200
    assert b"Inventory Dashboard" in response.data

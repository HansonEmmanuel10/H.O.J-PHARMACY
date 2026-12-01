import pytest
from datetime import date, timedelta

from app import create_app, db
from models.medicine import Medicine, MedicineBatch, get_available_batch_stock, search_medicines


@pytest.fixture
def app():
    application = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "SECRET_KEY": "test",
    })
    yield application


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def app_context(app):
    with app.app_context():
        yield


def test_medicine_creation(client, app_context):
    response = client.post("/inventory/new", data={
        "code": "MED-001",
        "name": "Paracetamol",
        "category": "Analgesic",
        "description": "Pain relief",
        "minimum_stock_threshold": "10",
    }, follow_redirects=True)

    assert response.status_code == 200
    medicine = Medicine.query.filter_by(code="MED-001").first()
    assert medicine is not None
    assert medicine.name == "Paracetamol"


def test_negative_quantity_and_duplicate_code_validation(client, app_context):
    medicine = Medicine(code="MED-002", name="Amoxicillin", category="Antibiotic", minimum_stock_threshold=5)
    db.session.add(medicine)
    db.session.commit()

    duplicate = client.post("/inventory/new", data={
        "code": "MED-002", "name": "Duplicate", "category": "Antibiotic", "minimum_stock_threshold": "5"
    })
    assert b"already exists" in duplicate.data

    response = client.post(f"/inventory/{medicine.id}/batches/new", data={
        "batch_number": "B-100",
        "quantity": "-1",
        "manufacture_date": date.today().isoformat(),
        "expiry_date": (date.today() + timedelta(days=365)).isoformat(),
        "unit_cost": "2.50",
        "selling_price": "4.00",
        "supplier": "Test Supplier",
        "storage_location": "Shelf A",
    })
    assert b"cannot be negative" in response.data or MedicineBatch.query.count() == 0


def test_search_filter_and_expired_batches(app_context, client):
    medicine = Medicine(code="MED-003", name="Cetirizine", category="Antihistamine", minimum_stock_threshold=3)
    db.session.add(medicine)
    db.session.flush()

    db.session.add_all([
        MedicineBatch(medicine_id=medicine.id, batch_number="OK-1", quantity=12,
                      manufacture_date=date.today() - timedelta(days=100), expiry_date=date.today() + timedelta(days=100),
                      unit_cost=1.00, selling_price=2.00, supplier="Supplier A", storage_location="A1"),
        MedicineBatch(medicine_id=medicine.id, batch_number="OLD-1", quantity=50,
                      manufacture_date=date.today() - timedelta(days=500), expiry_date=date.today() - timedelta(days=1),
                      unit_cost=1.00, selling_price=2.00, supplier="Supplier A", storage_location="A2"),
    ])
    db.session.commit()

    assert len(search_medicines("cetir")) == 1
    assert len(search_medicines("", "antihistamine")) == 1
    assert len(search_medicines("MED-003", "")) == 1

    response = client.get("/inventory/?q=cetir&category=Antihistamine")
    assert response.status_code == 200
    assert b"Cetirizine" in response.data

    assert get_available_batch_stock(medicine.id) == 12

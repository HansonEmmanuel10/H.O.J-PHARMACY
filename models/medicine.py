from datetime import date
from decimal import Decimal
from sqlalchemy import CheckConstraint, UniqueConstraint
from app import db


class Medicine(db.Model):
    __tablename__ = "medicines"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), nullable=False, unique=True, index=True)
    name = db.Column(db.String(120), nullable=False, index=True)
    category = db.Column(db.String(80), nullable=False, index=True)
    description = db.Column(db.Text)
    minimum_stock_threshold = db.Column(db.Integer, nullable=False, default=0)

    batches = db.relationship("MedicineBatch", back_populates="medicine", cascade="all, delete-orphan", lazy="select")

    __table_args__ = (
        CheckConstraint("minimum_stock_threshold >= 0", name="ck_medicine_minimum_stock"),
        UniqueConstraint("code", name="uq_medicine_code"),
    )


class MedicineBatch(db.Model):
    __tablename__ = "medicine_batches"

    id = db.Column(db.Integer, primary_key=True)
    medicine_id = db.Column(db.Integer, db.ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False, index=True)
    batch_number = db.Column(db.String(80), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=0)
    manufacture_date = db.Column(db.Date, nullable=False)
    expiry_date = db.Column(db.Date, nullable=False)
    unit_cost = db.Column(db.Numeric(12, 2), nullable=False)
    selling_price = db.Column(db.Numeric(12, 2), nullable=False)
    supplier = db.Column(db.String(120), nullable=False)
    storage_location = db.Column(db.String(120), nullable=False)

    medicine = db.relationship("Medicine", back_populates="batches")

    __table_args__ = (
        CheckConstraint("quantity >= 0", name="ck_batch_quantity"),
        CheckConstraint("unit_cost >= 0", name="ck_batch_unit_cost"),
        CheckConstraint("selling_price >= 0", name="ck_batch_selling_price"),
    )

    @property
    def expired(self):
        return self.expiry_date < date.today()


# Reusable helpers for inventory and sales modules.
def get_medicine_by_code(code):
    return Medicine.query.filter(db.func.lower(Medicine.code) == code.strip().lower()).first()


def get_medicine_by_id(medicine_id):
    return db.session.get(Medicine, medicine_id)


def search_medicines(query="", category=""):
    statement = Medicine.query
    if query:
        term = f"%{query.strip()}%"
        statement = statement.filter(db.or_(Medicine.name.ilike(term), Medicine.code.ilike(term)))
    if category:
        statement = statement.filter(db.func.lower(Medicine.category) == category.strip().lower())
    return statement.order_by(Medicine.name.asc()).all()


def get_available_batch_stock(medicine_id):
    """Return total usable quantity for a medicine, excluding expired batches."""
    medicine = db.session.get(Medicine, medicine_id)
    if not medicine:
        return 0
    return sum(batch.quantity for batch in medicine.batches if batch.expiry_date >= date.today())


def get_nonexpired_batches(medicine_id):
    """Get batches that may be sold, ordered by earliest expiry (FEFO)."""
    return (MedicineBatch.query
            .filter(MedicineBatch.medicine_id == medicine_id,
                    MedicineBatch.expiry_date >= date.today(),
                    MedicineBatch.quantity > 0)
            .order_by(MedicineBatch.expiry_date.asc(), MedicineBatch.id.asc())
            .all())

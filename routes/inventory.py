from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError

from app import db
from models.medicine import (
    Medicine,
    MedicineBatch,
    get_medicine_by_code,
    get_medicine_by_id,
    search_medicines,
)


inventory_bp = Blueprint("inventory", __name__, url_prefix="/inventory")


class ValidationError(ValueError):
    pass


def parse_date(value, field_name, required=True):
    if not value:
        if required:
            raise ValidationError(f"{field_name} is required.")
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError(f"{field_name} must be a valid date.")


def parse_nonnegative_int(value, field_name):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field_name} must be a whole number.")
    if parsed < 0:
        raise ValidationError(f"{field_name} cannot be negative.")
    return parsed


def parse_money(value, field_name):
    try:
        parsed = Decimal(str(value).strip())
    except (InvalidOperation, AttributeError):
        raise ValidationError(f"{field_name} must be a valid amount.")
    if not parsed.is_finite() or parsed < 0:
        raise ValidationError(f"{field_name} cannot be negative.")
    if parsed.as_tuple().exponent < -2:
        raise ValidationError(f"{field_name} cannot have more than 2 decimal places.")
    return parsed


def validate_medicine_form(form):
    code = (form.get("code") or "").strip()
    name = (form.get("name") or "").strip()
    category = (form.get("category") or "").strip()
    description = (form.get("description") or "").strip()

    if not code:
        raise ValidationError("Medicine code is required.")
    if len(code) > 50:
        raise ValidationError("Medicine code must be 50 characters or fewer.")
    if not name:
        raise ValidationError("Medicine name is required.")
    if len(name) > 120:
        raise ValidationError("Medicine name must be 120 characters or fewer.")
    if not category:
        raise ValidationError("Category is required.")
    threshold = parse_nonnegative_int(form.get("minimum_stock_threshold", 0), "Minimum stock threshold")

    return {
        "code": code,
        "name": name,
        "category": category,
        "description": description,
        "minimum_stock_threshold": threshold,
    }


def validate_batch_form(form):
    batch_number = (form.get("batch_number") or "").strip()
    supplier = (form.get("supplier") or "").strip()
    storage_location = (form.get("storage_location") or "").strip()

    if not batch_number:
        raise ValidationError("Batch number is required.")
    if len(batch_number) > 80:
        raise ValidationError("Batch number must be 80 characters or fewer.")

    quantity = parse_nonnegative_int(form.get("quantity"), "Quantity")
    manufacture_date = parse_date(form.get("manufacture_date"), "Manufacture date")
    expiry_date = parse_date(form.get("expiry_date"), "Expiry date")

    if expiry_date <= manufacture_date:
        raise ValidationError("Expiry date must be after the manufacture date.")
    if not supplier:
        raise ValidationError("Supplier is required.")
    if not storage_location:
        raise ValidationError("Storage location is required.")

    return {
        "batch_number": batch_number,
        "quantity": quantity,
        "manufacture_date": manufacture_date,
        "expiry_date": expiry_date,
        "unit_cost": parse_money(form.get("unit_cost"), "Unit cost"),
        "selling_price": parse_money(form.get("selling_price"), "Selling price"),
        "supplier": supplier,
        "storage_location": storage_location,
    }


@inventory_bp.route("/")
def list_inventory():
    query = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    medicines = search_medicines(query, category)
    categories = [row[0] for row in db.session.query(Medicine.category).distinct().order_by(Medicine.category).all()]
    return render_template("inventory.html", medicines=medicines, categories=categories,
                           query=query, selected_category=category, today=date.today())


@inventory_bp.route("/new", methods=["GET", "POST"])
def add_medicine():
    if request.method == "POST":
        try:
            data = validate_medicine_form(request.form)
            existing = get_medicine_by_code(data["code"])
            if existing:
                raise ValidationError("A medicine with this code already exists.")
            medicine = Medicine(**data)
            db.session.add(medicine)
            db.session.commit()
            flash("Medicine created successfully.", "success")
            return redirect(url_for("inventory.view_medicine", medicine_id=medicine.id))
        except ValidationError as exc:
            flash(str(exc), "danger")
        except IntegrityError:
            db.session.rollback()
            flash("A medicine with this code already exists.", "danger")
    return render_template("medicine_form.html", medicine=None)


@inventory_bp.route("/<int:medicine_id>", methods=["GET"])
def view_medicine(medicine_id):
    medicine = get_medicine_by_id(medicine_id)
    if not medicine:
        flash("Medicine not found.", "danger")
        return redirect(url_for("inventory.list_inventory"))
    return render_template("medicine_detail.html", medicine=medicine, today=date.today())


@inventory_bp.route("/<int:medicine_id>/edit", methods=["GET", "POST"])
def edit_medicine(medicine_id):
    medicine = get_medicine_by_id(medicine_id)
    if not medicine:
        flash("Medicine not found.", "danger")
        return redirect(url_for("inventory.list_inventory"))

    if request.method == "POST":
        try:
            data = validate_medicine_form(request.form)
            existing = get_medicine_by_code(data["code"])
            if existing and existing.id != medicine.id:
                raise ValidationError("A medicine with this code already exists.")
            for key, value in data.items():
                setattr(medicine, key, value)
            db.session.commit()
            flash("Medicine details updated.", "success")
            return redirect(url_for("inventory.view_medicine", medicine_id=medicine.id))
        except ValidationError as exc:
            flash(str(exc), "danger")
        except IntegrityError:
            db.session.rollback()
            flash("A medicine with this code already exists.", "danger")

    return render_template("medicine_form.html", medicine=medicine)


@inventory_bp.route("/<int:medicine_id>/batches/new", methods=["POST"])
def add_batch(medicine_id):
    medicine = get_medicine_by_id(medicine_id)
    if not medicine:
        flash("Medicine not found.", "danger")
        return redirect(url_for("inventory.list_inventory"))
    try:
        data = validate_batch_form(request.form)
        batch = MedicineBatch(medicine_id=medicine.id, **data)
        db.session.add(batch)
        db.session.commit()
        flash("Medicine batch added.", "success")
    except ValidationError as exc:
        flash(str(exc), "danger")
    except IntegrityError:
        db.session.rollback()
        flash("Could not save the batch.", "danger")
    return redirect(url_for("inventory.view_medicine", medicine_id=medicine.id))


@inventory_bp.route("/<int:medicine_id>/batches/<int:batch_id>/edit", methods=["POST"])
def edit_batch(medicine_id, batch_id):
    batch = db.session.get(MedicineBatch, batch_id)
    if not batch or batch.medicine_id != medicine_id:
        flash("Batch not found.", "danger")
        return redirect(url_for("inventory.view_medicine", medicine_id=medicine_id))
    try:
        data = validate_batch_form(request.form)
        for key, value in data.items():
            setattr(batch, key, value)
        db.session.commit()
        flash("Batch updated.", "success")
    except ValidationError as exc:
        flash(str(exc), "danger")
    except IntegrityError:
        db.session.rollback()
        flash("Could not update the batch.", "danger")
    return redirect(url_for("inventory.view_medicine", medicine_id=medicine_id))


@inventory_bp.route("/<int:medicine_id>/batches/<int:batch_id>/delete", methods=["POST"])
def delete_batch(medicine_id, batch_id):
    batch = db.session.get(MedicineBatch, batch_id)
    if batch and batch.medicine_id == medicine_id:
        db.session.delete(batch)
        db.session.commit()
        flash("Batch deleted.", "success")
    else:
        flash("Batch not found.", "danger")
    return redirect(url_for("inventory.view_medicine", medicine_id=medicine_id))

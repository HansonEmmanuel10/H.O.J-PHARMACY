from datetime import date
from decimal import Decimal, InvalidOperation
import re

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from models import get_db

suppliers_bp = Blueprint("suppliers", __name__, url_prefix="/suppliers")


def validate_supplier(form):
    values = {
        "name": (form.get("name") or "").strip(),
        "contact_person": (form.get("contact_person") or "").strip(),
        "phone": (form.get("phone") or "").strip(),
        "email": (form.get("email") or "").strip(),
        "address": (form.get("address") or "").strip(),
    }
    if not values["name"]:
        raise ValueError("Supplier name is required")
    if not values["contact_person"]:
        raise ValueError("Contact person is required")
    if not re.fullmatch(r"[0-9()+ -]{7,30}", values["phone"]):
        raise ValueError("Phone number is invalid")
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", values["email"]):
        raise ValueError("Email address is invalid")
    if not values["address"]:
        raise ValueError("Address is required")
    return values


def positive_int(value, label):
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be a whole number")
    if number <= 0:
        raise ValueError(f"{label} must be greater than zero")
    return number


def iso_date(value, label):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} is invalid")


@suppliers_bp.route("/")
def supplier_list():
    query = (request.args.get("q") or "").strip()
    db = get_db(current_app)
    if query:
        pattern = f"%{query}%"
        rows = db.execute("""
            SELECT * FROM suppliers
            WHERE name LIKE ? OR contact_person LIKE ? OR phone LIKE ? OR email LIKE ?
            ORDER BY name
        """, (pattern, pattern, pattern, pattern)).fetchall()
    else:
        rows = db.execute("SELECT * FROM suppliers ORDER BY name").fetchall()
    db.close()
    return render_template("suppliers/list.html", suppliers=rows, query=query)


@suppliers_bp.route("/new", methods=["GET", "POST"])
def supplier_new():
    if request.method == "POST":
        db = get_db(current_app)
        try:
            values = validate_supplier(request.form)
            duplicate = db.execute("SELECT id FROM suppliers WHERE lower(name) = lower(?)", (values["name"],)).fetchone()
            if duplicate:
                raise ValueError("A supplier with this name already exists")
            db.execute("""
                INSERT INTO suppliers(name, contact_person, phone, email, address)
                VALUES (?, ?, ?, ?, ?)
            """, tuple(values.values()))
            db.commit()
            db.close()
            flash("Supplier registered successfully", "success")
            return redirect(url_for("suppliers.supplier_list"))
        except ValueError as exc:
            db.close()
            flash(str(exc), "danger")
            return render_template("suppliers/form.html", supplier=None), 400
    return render_template("suppliers/form.html", supplier=None)


@suppliers_bp.route("/<int:supplier_id>/edit", methods=["GET", "POST"])
def supplier_edit(supplier_id):
    db = get_db(current_app)
    supplier = db.execute("SELECT * FROM suppliers WHERE id = ?", (supplier_id,)).fetchone()
    if supplier is None:
        db.close()
        return render_template("suppliers/not_found.html"), 404

    if request.method == "POST":
        try:
            values = validate_supplier(request.form)
            duplicate = db.execute(
                "SELECT id FROM suppliers WHERE lower(name)=lower(?) AND id != ?",
                (values["name"], supplier_id),
            ).fetchone()
            if duplicate:
                raise ValueError("A supplier with this name already exists")
            db.execute("""
                UPDATE suppliers
                SET name=?, contact_person=?, phone=?, email=?, address=?
                WHERE id=?
            """, (*values.values(), supplier_id))
            db.commit()
            db.close()
            flash("Supplier updated successfully", "success")
            return redirect(url_for("suppliers.supplier_list"))
        except ValueError as exc:
            db.close()
            flash(str(exc), "danger")
            supplier = dict(supplier)
            supplier.update(values if "values" in locals() else request.form)
            return render_template("suppliers/form.html", supplier=supplier), 400

    db.close()
    return render_template("suppliers/form.html", supplier=supplier)


@suppliers_bp.route("/receipts/new", methods=["GET", "POST"])
def receive_stock():
    db = get_db(current_app)
    suppliers = db.execute("SELECT * FROM suppliers ORDER BY name").fetchall()
    medicines = db.execute("SELECT * FROM medicines ORDER BY name").fetchall()

    if request.method == "POST":
        try:
            supplier_id = positive_int(request.form.get("supplier_id"), "Supplier")
            medicine_id = positive_int(request.form.get("medicine_id"), "Medicine")
            quantity = positive_int(request.form.get("quantity_received"), "Quantity received")
            batch_number = (request.form.get("batch_number") or "").strip()
            expiry = iso_date(request.form.get("expiry_date"), "Expiry date")
            received_on = iso_date(request.form.get("date_received"), "Date received")

            if not batch_number:
                raise ValueError("Batch number is required")
            if expiry <= received_on:
                raise ValueError("Expiry date must be after the date received")

            try:
                cost = Decimal(request.form.get("purchase_cost") or "")
            except (InvalidOperation, TypeError):
                raise ValueError("Purchase cost is invalid")
            if cost <= 0:
                raise ValueError("Purchase cost must be greater than zero")

            if db.execute("SELECT id FROM suppliers WHERE id=?", (supplier_id,)).fetchone() is None:
                raise ValueError("Invalid supplier")
            if db.execute("SELECT id FROM medicines WHERE id=?", (medicine_id,)).fetchone() is None:
                raise ValueError("Invalid medicine")

            db.execute("BEGIN")
            batch = db.execute(
                "SELECT * FROM stock_batches WHERE medicine_id=? AND batch_number=?",
                (medicine_id, batch_number),
            ).fetchone()

            if batch:
                db.execute(
                    "UPDATE stock_batches SET quantity=quantity+?, expiry_date=? WHERE id=?",
                    (quantity, expiry.isoformat(), batch["id"]),
                )
                batch_id = batch["id"]
            else:
                cursor = db.execute("""
                    INSERT INTO stock_batches(medicine_id, batch_number, quantity, expiry_date)
                    VALUES (?, ?, ?, ?)
                """, (medicine_id, batch_number, quantity, expiry.isoformat()))
                batch_id = cursor.lastrowid

            db.execute("""
                INSERT INTO stock_receipts
                    (supplier_id, medicine_id, batch_id, batch_number, quantity_received,
                     expiry_date, purchase_cost, date_received)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (supplier_id, medicine_id, batch_id, batch_number, quantity,
                  expiry.isoformat(), str(cost), received_on.isoformat()))
            db.commit()
            db.close()
            flash("Stock received and inventory updated successfully", "success")
            return redirect(url_for("suppliers.transaction_history"))
        except (ValueError, Exception) as exc:
            db.rollback()
            db.close()
            if isinstance(exc, ValueError):
                flash(str(exc), "danger")
                return render_template("suppliers/receive.html", suppliers=suppliers, medicines=medicines,
                                       today=date.today().isoformat()), 400
            raise

    db.close()
    return render_template("suppliers/receive.html", suppliers=suppliers, medicines=medicines,
                           today=date.today().isoformat())


@suppliers_bp.route("/adjustments", methods=["POST"])
def adjust_stock():
    try:
        batch_id = positive_int(request.form.get("batch_id"), "Batch")
        change = int(request.form.get("quantity_change") or 0)
        reason = (request.form.get("reason") or "").strip()
        if change == 0:
            raise ValueError("Quantity adjustment cannot be zero")
        if not reason:
            raise ValueError("Adjustment reason is required")

        db = get_db(current_app)
        batch = db.execute("SELECT * FROM stock_batches WHERE id=?", (batch_id,)).fetchone()
        if batch is None:
            db.close()
            raise ValueError("Invalid batch")
        if batch["quantity"] + change < 0:
            db.close()
            raise ValueError("Adjustment would create negative stock")

        db.execute("BEGIN")
        db.execute("UPDATE stock_batches SET quantity=? WHERE id=?", (batch["quantity"] + change, batch_id))
        db.execute("""
            INSERT INTO stock_adjustments(medicine_id, batch_id, quantity_change, reason)
            VALUES (?, ?, ?, ?)
        """, (batch["medicine_id"], batch_id, change, reason))
        db.commit()
        db.close()
        flash("Stock adjustment recorded", "success")
    except (TypeError, ValueError) as exc:
        flash(str(exc), "danger")
    return redirect(url_for("suppliers.transaction_history"))


@suppliers_bp.route("/history")
def transaction_history():
    db = get_db(current_app)
    receipts = db.execute("""
        SELECT r.*, s.name AS supplier_name, m.name AS medicine_name
        FROM stock_receipts r
        JOIN suppliers s ON s.id=r.supplier_id
        JOIN medicines m ON m.id=r.medicine_id
        ORDER BY r.created_at DESC, r.id DESC
    """).fetchall()
    adjustments = db.execute("""
        SELECT a.*, m.name AS medicine_name, sb.batch_number
        FROM stock_adjustments a
        JOIN medicines m ON m.id=a.medicine_id
        JOIN stock_batches sb ON sb.id=a.batch_id
        ORDER BY a.created_at DESC, a.id DESC
    """).fetchall()
    db.close()
    return render_template("suppliers/history.html", receipts=receipts, adjustments=adjustments)

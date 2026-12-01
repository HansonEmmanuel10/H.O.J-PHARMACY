from datetime import date, timedelta

from flask import Blueprint, Response, abort, jsonify, redirect, render_template, session, url_for

from database import get_db


dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/dashboard")


def login_required(view):
    """Protect dashboard views using the shared session contract.

    The team authentication module should set session['user_id'].  This
    decorator redirects unauthenticated users instead of exposing data.
    """
    from functools import wraps

    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


def get_dashboard_metrics(db, today=None, near_expiry_days=30):
    today = today or date.today()
    near_expiry_limit = today + timedelta(days=near_expiry_days)

    medicines = db.execute(
        """
        SELECT m.id, m.name, m.category, m.minimum_stock,
               COALESCE(SUM(CASE WHEN sb.expiry_date >= ? THEN sb.quantity ELSE 0 END), 0) AS quantity
        FROM medicines m
        LEFT JOIN stock_batches sb ON sb.medicine_id = m.id
        GROUP BY m.id, m.name, m.category, m.minimum_stock
        ORDER BY m.name
        """
        , (today.isoformat(),)).fetchall()

    total_medicines = len(medicines)
    total_stock_units = sum(int(row["quantity"] or 0) for row in medicines)
    low_stock = [
        row for row in medicines
        if 0 < int(row["quantity"] or 0) < int(row["minimum_stock"] or 0)
    ]
    out_of_stock = [row for row in medicines if int(row["quantity"] or 0) <= 0]

    batch_rows = db.execute(
        """
        SELECT sb.id, sb.quantity, sb.expiry_date, m.name
        FROM stock_batches sb
        JOIN medicines m ON m.id = sb.medicine_id
        """
    ).fetchall()

    expired = []
    near_expiry = []
    for row in batch_rows:
        expiry_text = row["expiry_date"]
        try:
            expiry = date.fromisoformat(expiry_text[:10])
        except (TypeError, ValueError):
            continue
        if expiry < today:
            expired.append(dict(row))
        elif expiry <= near_expiry_limit:
            near_expiry.append(dict(row))

    today_sales = db.execute(
        """
        SELECT COALESCE(SUM(total_amount), 0) AS amount
        FROM sales
        WHERE date(sold_at) = date(?)
        """,
        (today.isoformat(),),
    ).fetchone()["amount"] or 0

    return {
        "total_medicines": total_medicines,
        "total_stock_units": total_stock_units,
        "low_stock_medicines": len(low_stock),
        "out_of_stock_medicines": len(out_of_stock),
        "expired_medicines": len(expired),
        "near_expiry_medicines": len(near_expiry),
        "todays_sales": float(today_sales),
        "low_stock_rows": low_stock,
        "out_of_stock_rows": out_of_stock,
        "expired_rows": expired,
        "near_expiry_rows": near_expiry,
    }


def get_chart_data(db):
    stock_rows = db.execute(
        """
        SELECT m.name,
               COALESCE(SUM(sb.quantity), 0) AS quantity
        FROM medicines m
        LEFT JOIN stock_batches sb ON sb.medicine_id = m.id
        GROUP BY m.id, m.name
        ORDER BY quantity DESC
        LIMIT 8
        """
    ).fetchall()

    sales_rows = db.execute(
        """
        SELECT date(sold_at) AS sale_date,
               SUM(total_amount) AS amount
        FROM sales
        GROUP BY date(sold_at)
        ORDER BY sale_date DESC
        LIMIT 7
        """
    ).fetchall()
    sales_rows.reverse()

    return {
        "stock_labels": [row["name"] for row in stock_rows],
        "stock_values": [int(row["quantity"] or 0) for row in stock_rows],
        "sales_labels": [row["sale_date"] for row in sales_rows],
        "sales_values": [float(row["amount"] or 0) for row in sales_rows],
    }


@dashboard_bp.route("/")
@login_required
def dashboard():
    try:
        db = get_db()
        metrics = get_dashboard_metrics(db)
        charts = get_chart_data(db)
        return render_template(
            "dashboard.html",
            metrics=metrics,
            charts=charts,
            active_page="dashboard",
        )
    except Exception as exc:
        current_app_logger = __import__("logging").getLogger(__name__)
        current_app_logger.exception("Dashboard data could not be loaded")
        abort(500)

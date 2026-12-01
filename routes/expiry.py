from flask import Blueprint, render_template, request, Response, current_app
from models import get_inventory_alerts

expiry_bp = Blueprint("expiry", __name__)


def warning_days():
    value = request.args.get("days", current_app.config["EXPIRY_WARNING_DAYS"])
    try:
        return max(1, min(int(value), 365))
    except (TypeError, ValueError):
        return current_app.config["EXPIRY_WARNING_DAYS"]


@expiry_bp.route("/expiry")
def expiry_alerts():
    data = get_inventory_alerts(
        current_app,
        warning_days=warning_days(),
        search=request.args.get("search", ""),
        status=request.args.get("status", "all"),
    )
    data.update({
        "selected_days": warning_days(),
        "search": request.args.get("search", ""),
        "selected_status": request.args.get("status", "all"),
    })
    return render_template("expiry.html", **data)


@expiry_bp.route("/expiry/report")
def expiry_report():
    data = get_inventory_alerts(current_app, warning_days=warning_days())
    lines = ["JPMS Expiry and Stock Shortage Report", f"Generated: {data['today'].isoformat()}", ""]

    lines.extend(["EXPIRED BATCHES"])
    lines.extend([f"{i['medicine_name']},{i['batch_number']},{i['quantity']},{i['expiry_date']}" for i in data["expired_batches"]])
    lines.extend(["", "NEAR-EXPIRY BATCHES"])
    lines.extend([f"{i['medicine_name']},{i['batch_number']},{i['quantity']},{i['expiry_date']}" for i in data["near_expiry_batches"]])
    lines.extend(["", "LOW-STOCK MEDICINES"])
    lines.extend([f"{i['name']},{i['available_quantity']},{i['minimum_stock']}" for i in data["low_stock"]])
    lines.extend(["", "OUT-OF-STOCK MEDICINES"])
    lines.extend([f"{i['name']},0,{i['minimum_stock']}" for i in data["out_of_stock"]])

    return Response("\n".join(lines), mimetype="text/csv", headers={
        "Content-Disposition": "attachment; filename=expiry_stock_report.csv"
    })

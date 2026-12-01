import os
from flask import Flask, render_template
from dotenv import load_dotenv

from models import init_db, get_inventory_alerts
from routes.expiry import expiry_bp
from routes.suppliers import suppliers_bp

load_dotenv()


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.getenv("SECRET_KEY", "development-only"),
        DATABASE_PATH=os.getenv("DATABASE_PATH", "instance/pharmacy.db"),
        EXPIRY_WARNING_DAYS=int(os.getenv("EXPIRY_WARNING_DAYS", "30")),
    )
    if test_config:
        app.config.update(test_config)

    init_db(app)
    app.register_blueprint(expiry_bp)
    app.register_blueprint(suppliers_bp)

    @app.route("/")
    def dashboard():
        data = get_inventory_alerts(app, app.config["EXPIRY_WARNING_DAYS"])
        summary = {
            "expired_batches": len(data["expired_batches"]),
            "near_expiry_batches": len(data["near_expiry_batches"]),
            "low_stock": len(data["low_stock"]),
            "out_of_stock": len(data["out_of_stock"]),
        }
        return render_template("dashboard.html", summary=summary, today=data["today"], warning_limit=data["warning_limit"])

    return app


if __name__ == "__main__":
    create_app().run(debug=True)

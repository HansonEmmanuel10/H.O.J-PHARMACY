import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from database import close_db, get_db, init_db
from models import get_inventory_alerts, init_db as init_shared_db
from routes.dashboard import dashboard_bp
from routes.expiry import expiry_bp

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

    with app.app_context():
        init_shared_db(app)
        init_db(app)
    app.register_blueprint(expiry_bp)
    app.register_blueprint(dashboard_bp)

    @app.route("/")
    def index():
        if session.get("user_id"):
            return redirect(url_for("dashboard.dashboard"))
        return redirect(url_for("login"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            username = (request.form.get("username") or "").strip()
            password = request.form.get("password") or ""
            conn = get_db(app)

            try:
                user = conn.execute(
                    "SELECT id, username, password_hash, role FROM users WHERE username = ?",
                    (username,),
                ).fetchone()
            except Exception:
                flash("Authentication is temporarily unavailable.", "danger")
                return render_template("login.html"), 503

            if user and check_password_hash(user["password_hash"], password):
                session.clear()
                session["user_id"] = user["id"]
                session["username"] = user["username"]
                session["role"] = user["role"]
                session.permanent = True
                return redirect(url_for("dashboard.dashboard"))

            flash("Invalid username or password.", "danger")

        return render_template("login.html")

    @app.route("/logout")
    def logout():
        session.clear()
        flash("You have been logged out.", "success")
        return redirect(url_for("login"))

    @app.teardown_appcontext
    def close_database(exception=None):
        close_db(exception)

    return app


if __name__ == "__main__":
    create_app().run(debug=os.getenv("FLASK_DEBUG") == "1")

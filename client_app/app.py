import logging
import os
import secrets
from logging.handlers import RotatingFileHandler
from functools import wraps
from flask import Flask, render_template, request, session, jsonify, redirect, url_for, flash
from flask_session import Session
import requests
from werkzeug.exceptions import HTTPException
from dotenv import load_dotenv

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.getenv("SECRET_KEY"),
        SESSION_TYPE="filesystem",
        SESSION_FILE_DIR=os.path.join(os.getcwd(), "client_app", "flask_session"),
        SESSION_PERMANENT=False,
        SESSION_USE_SIGNER=True,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("SESSION_COOKIE_SECURE", "false").strip().lower() in {"1", "true", "yes"},
        API_BASE_URL=os.getenv("API_BASE_URL", "http://127.0.0.1:5001"),
        TESTING=False,
    )
    if test_config:
        app.config.update(test_config)
    secret_key = app.config.get("SECRET_KEY")
    if not isinstance(secret_key, str) or not secret_key:
        raise RuntimeError("Set the SECRET_KEY environment variable before starting the client.")
    if not app.config.get("TESTING") and len(secret_key) < 32:
        raise RuntimeError("SECRET_KEY must contain at least 32 characters.")
    os.makedirs(app.config["SESSION_FILE_DIR"], exist_ok=True)
    Session(app)

    os.makedirs("logs", exist_ok=True)
    handler = RotatingFileHandler("logs/client.log", maxBytes=500_000, backupCount=3)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    app.logger.setLevel(logging.INFO)
    app.logger.addHandler(handler)

    def api_request(method, path, **kwargs):
        token = session.get("api_token")
        headers = kwargs.pop("headers", {})
        if token:
            headers["Authorization"] = f"Bearer {token}"
        try:
            response = requests.request(
                method, app.config["API_BASE_URL"] + path,
                headers=headers, timeout=5, **kwargs
            )
            if response.status_code == 401:
                session.clear()
            return response
        except requests.RequestException as exc:
            app.logger.warning(
                "API request failed method=%s path=%s error=%s",
                method,
                path,
                type(exc).__name__,
            )
            return None

    def login_required(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not session.get("api_token"):
                if request.path.startswith("/client/"):
                    return jsonify({"success": False, "message": "Please sign in again."}), 401
                return redirect(url_for("login_page"))
            return fn(*args, **kwargs)
        return wrapper

    def csrf_valid():
        supplied = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")
        return bool(session.get("csrf_token")) and secrets.compare_digest(
            supplied, session.get("csrf_token", "")
        )

    @app.get("/")
    def home():
        return redirect(url_for("dashboard") if session.get("api_token") else url_for("login_page"))

    @app.get("/login")
    def login_page():
        if session.get("api_token"):
            return redirect(url_for("dashboard"))
        return render_template("login.html")

    @app.post("/client/login")
    def login():
        data = request.get_json(silent=True) or {}
        response = api_request("POST", "/api/auth/login", json=data, headers={})
        if response is None:
            return jsonify({"success": False, "message": "The API is unavailable. Start the API server first."}), 503
        payload = response.json()
        if response.ok:
            session.clear()
            session["api_token"] = payload["access_token"]
            session["user"] = payload["user"]
            session["csrf_token"] = secrets.token_urlsafe(32)
            app.logger.info("Client login successful user_id=%s", payload["user"]["id"])
            return jsonify({"success": True, "user": payload["user"]})
        app.logger.warning("Client login failed")
        return jsonify({"success": False, "message": payload.get("message", "Login failed.")}), response.status_code

    @app.post("/client/logout")
    @login_required
    def logout():
        if not csrf_valid():
            return jsonify({"success": False, "message": "Invalid CSRF token."}), 400
        session.clear()
        return jsonify({"success": True, "message": "Signed out."})

    @app.get("/dashboard")
    @login_required
    def dashboard():
        return render_template(
            "dashboard.html", user=session.get("user"),
            csrf_token=session.get("csrf_token")
        )

    @app.get("/requests")
    @login_required
    def requests_page():
        status = request.args.get("status", "")
        if status not in {"Pending", "Approved", "Rejected"}:
            flash("Choose a valid request status.", "warning")
            return redirect(url_for("dashboard"))
        response = api_request("GET", "/api/leaves", params={"status": status})
        if response is None:
            flash("The API is unavailable. Please try again.", "danger")
            return redirect(url_for("dashboard"))
        if not response.ok:
            flash(
                response.json().get("message", "Could not load leave requests."),
                "danger",
            )
            return redirect(url_for("dashboard"))
        return render_template(
            "requests.html",
            leaves=response.json().get("leaves", []),
            status=status,
            user=session.get("user"),
            csrf_token=session.get("csrf_token"),
        )

    @app.get("/employees/<int:employee_id>/history")
    @login_required
    def employee_history_page(employee_id):
        if session.get("user", {}).get("role") != "Admin":
            flash("Only administrators can view employee history.", "warning")
            return redirect(url_for("dashboard"))

        params = {"employee_id": employee_id}
        status = request.args.get("status", "")
        if status:
            if status not in {"Pending", "Approved", "Rejected"}:
                flash("Choose a valid request status.", "warning")
                return redirect(url_for("employee_history_page", employee_id=employee_id))
            params["status"] = status
        response = api_request("GET", "/api/leaves", params=params)
        if response is None:
            flash("The API is unavailable. Please try again.", "danger")
            return redirect(url_for("dashboard"))
        if not response.ok:
            flash(
                response.json().get("message", "Could not load employee history."),
                "danger",
            )
            return redirect(url_for("dashboard"))
        leaves = response.json().get("leaves", [])
        employee_name = leaves[0]["employee_name"] if leaves else f"Employee {employee_id}"
        return render_template(
            "employee_history.html",
            leaves=leaves,
            employee_id=employee_id,
            employee_name=employee_name,
            status=status,
            user=session.get("user"),
            csrf_token=session.get("csrf_token"),
        )

    @app.get("/leaves/<int:leave_id>/edit")
    @login_required
    def edit_leave_page(leave_id):
        if session.get("user", {}).get("role") != "Employee":
            flash("Only employees can edit leave requests.", "warning")
            return redirect(url_for("dashboard"))

        response = api_request("GET", f"/api/leaves/{leave_id}")
        if response is None:
            flash("The API is unavailable. Please try again.", "danger")
            return redirect(url_for("dashboard"))
        if not response.ok:
            flash(
                response.json().get("message", "Could not load leave request."),
                "danger",
            )
            return redirect(url_for("dashboard"))
        leave = response.json()["leave"]
        if leave.get("status") != "Pending":
            flash("Only pending requests can be edited.", "warning")
            return redirect(url_for("dashboard"))

        return render_template(
            "edit_leave.html",
            leave=leave,
            user=session.get("user"),
            csrf_token=session.get("csrf_token"),
        )

    @app.get("/leaves/<int:leave_id>/decision")
    @login_required
    def decide_leave_page(leave_id):
        if session.get("user", {}).get("role") != "Admin":
            flash("Only administrators can decide leave requests.", "warning")
            return redirect(url_for("dashboard"))

        response = api_request("GET", f"/api/leaves/{leave_id}")
        if response is None:
            flash("The API is unavailable. Please try again.", "danger")
            return redirect(url_for("dashboard"))
        if not response.ok:
            flash(
                response.json().get("message", "Could not load leave request."),
                "danger",
            )
            return redirect(url_for("dashboard"))
        leave = response.json()["leave"]
        if leave.get("status") != "Pending":
            flash("Only pending requests can be decided.", "warning")
            return redirect(url_for("requests_page", status="Pending"))

        return render_template(
            "decide_leave.html",
            leave=leave,
            user=session.get("user"),
            csrf_token=session.get("csrf_token"),
        )

    @app.get("/client/leaves")
    @login_required
    def list_leaves():
        response = api_request("GET", "/api/leaves", params=request.args)
        if response is None:
            return jsonify({"success": False, "message": "API server is unavailable."}), 503
        return (response.content, response.status_code, {"Content-Type": "application/json"})

    @app.post("/client/leaves")
    @login_required
    def create_leave():
        if not csrf_valid():
            return jsonify({"success": False, "message": "Invalid CSRF token."}), 400
        response = api_request("POST", "/api/leaves", json=request.get_json(silent=True) or {})
        return relay(response)

    @app.patch("/client/leaves/<int:leave_id>")
    @login_required
    def update_leave(leave_id):
        if not csrf_valid():
            return jsonify({"success": False, "message": "Invalid CSRF token."}), 400
        response = api_request("PATCH", f"/api/leaves/{leave_id}", json=request.get_json(silent=True) or {})
        return relay(response)

    @app.delete("/client/leaves/<int:leave_id>")
    @login_required
    def delete_leave(leave_id):
        if not csrf_valid():
            return jsonify({"success": False, "message": "Invalid CSRF token."}), 400
        response = api_request("DELETE", f"/api/leaves/{leave_id}")
        return relay(response)

    @app.patch("/client/leaves/<int:leave_id>/decision")
    @login_required
    def decide_leave(leave_id):
        if not csrf_valid():
            return jsonify({"success": False, "message": "Invalid CSRF token."}), 400
        response = api_request("PATCH", f"/api/leaves/{leave_id}/decision", json=request.get_json(silent=True) or {})
        return relay(response)

    def relay(response):
        if response is None:
            return jsonify({"success": False, "message": "API server is unavailable."}), 503
        return (response.content, response.status_code, {"Content-Type": "application/json"})

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        if request.path.startswith("/client/"):
            return jsonify({"success": False, "message": error.description}), error.code
        return error

    @app.errorhandler(Exception)
    def handle_unexpected(error):
        app.logger.exception("Unexpected client error")
        if request.path.startswith("/client/"):
            return jsonify({"success": False, "message": "An unexpected error occurred."}), 500
        return "An unexpected error occurred.", 500

    app.logger.info(
        "Client application started session_cookie_secure=%s",
        app.config["SESSION_COOKIE_SECURE"],
    )
    return app

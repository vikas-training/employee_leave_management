import logging
import os
from logging.handlers import RotatingFileHandler
from flask import Flask, jsonify
from flask_caching import Cache
from flask_jwt_extended import JWTManager
from flask_sqlalchemy import SQLAlchemy
from werkzeug.exceptions import HTTPException
from dotenv import load_dotenv

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

db = SQLAlchemy()
jwt = JWTManager()
cache = Cache()

def configure_logging(app, filename):
    os.makedirs("logs", exist_ok=True)
    handler = RotatingFileHandler(filename, maxBytes=500_000, backupCount=3)
    handler.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s %(message)s"
    ))
    app.logger.setLevel(logging.INFO)
    app.logger.addHandler(handler)

def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", "sqlite:///leave_management.db"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        JWT_SECRET_KEY=os.getenv("JWT_SECRET_KEY"),
        JWT_ACCESS_TOKEN_EXPIRES=3600,
        CACHE_TYPE="SimpleCache",
        CACHE_DEFAULT_TIMEOUT=30,
    )
    if test_config:
        app.config.update(test_config)
    jwt_secret = app.config.get("JWT_SECRET_KEY")
    if not isinstance(jwt_secret, str) or not jwt_secret:
        raise RuntimeError("Set the JWT_SECRET_KEY environment variable before starting the API.")
    if not app.config.get("TESTING") and len(jwt_secret) < 32:
        raise RuntimeError("JWT_SECRET_KEY must contain at least 32 characters.")

    db.init_app(app)
    jwt.init_app(app)
    cache.init_app(app)
    configure_logging(app, app.config.get("LOG_FILE", "logs/api.log"))

    @jwt.unauthorized_loader
    def handle_missing_token(_reason):
        return jsonify({"success": False, "message": "Authentication is required."}), 401

    @jwt.invalid_token_loader
    def handle_invalid_token(_reason):
        return jsonify({"success": False, "message": "Authentication token is invalid."}), 401

    @jwt.expired_token_loader
    def handle_expired_token(_jwt_header, _jwt_payload):
        return jsonify({"success": False, "message": "Authentication token has expired."}), 401

    from .routes.auth import auth_bp
    from .routes.leaves import leaves_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(leaves_bp)

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "service": "leave-api"})

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        return jsonify({"success": False, "message": error.description}), error.code

    @app.errorhandler(Exception)
    def handle_unexpected(error):
        app.logger.exception("Unexpected API error")
        return jsonify({"success": False, "message": "An unexpected error occurred."}), 500

    app.logger.info("API application started cache_type=%s", app.config["CACHE_TYPE"])
    return app

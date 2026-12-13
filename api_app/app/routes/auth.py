from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity, get_jwt
from .. import db
from ..models import Employee
from ..utils import error

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error("Request body must be a JSON object.", 400)
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password", "")
    user = Employee.query.filter_by(email=email).first()
    if not user or not user.is_active or not isinstance(password, str) or not user.check_password(password):
        current_app.logger.warning("Login failed")
        return error("Invalid email or password.", 401)
    token = create_access_token(identity=str(user.id), additional_claims={"role": user.role})
    current_app.logger.info("Login successful employee_id=%s", user.id)
    return jsonify({"success": True, "access_token": token, "user": user.to_dict()}), 200

@auth_bp.get("/me")
@jwt_required()
def me():
    user = db.session.get(Employee, int(get_jwt_identity()))
    if not user or not user.is_active:
        return error("Account is unavailable.", 401)
    return jsonify({"success": True, "user": user.to_dict()})

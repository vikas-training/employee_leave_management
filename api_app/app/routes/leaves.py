from datetime import date
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt, get_jwt_identity
from .. import db, cache
from ..models import Employee, LeaveRequest
from ..utils import roles_required, error

leaves_bp = Blueprint("leaves", __name__, url_prefix="/api/leaves")
ALLOWED_TYPES = {"Annual", "Sick", "Casual", "Unpaid"}

def parse_fields(data, creating=False):
    required = ("leave_type", "start_date", "end_date", "reason")
    if creating and any(not data.get(field) for field in required):
        raise ValueError("All leave fields are required.")
    values = {}
    for field in required:
        if field in data:
            value = data[field]
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field.replace('_', ' ').title()} is required.")
            values[field] = value.strip()
    if "leave_type" in values and values["leave_type"] not in ALLOWED_TYPES:
        raise ValueError("Choose a valid leave type.")
    for field in ("start_date", "end_date"):
        if field in values:
            try:
                values[field] = date.fromisoformat(values[field])
            except ValueError:
                raise ValueError("Dates must use YYYY-MM-DD format.")
    if "start_date" in values and "end_date" in values and values["end_date"] < values["start_date"]:
        raise ValueError("End date cannot be before start date.")
    today = date.today()
    if values.get("start_date") and values["start_date"] < today:
        raise ValueError("Start date cannot be in the past.")
    if values.get("end_date") and values["end_date"] < today:
        raise ValueError("End date cannot be in the past.")
    if "reason" in values and len(values["reason"]) > 500:
        raise ValueError("Reason must be 500 characters or fewer.")
    return values

def invalidate_leave_cache():
    cache.clear()

def has_conflicting_leave(employee_id, start_date, end_date, exclude_id=None):
    query = LeaveRequest.query.filter(
        LeaveRequest.employee_id == employee_id,
        LeaveRequest.status.in_({"Pending", "Approved"}),
        LeaveRequest.start_date <= end_date,
        LeaveRequest.end_date >= start_date,
    )
    if exclude_id is not None:
        query = query.filter(LeaveRequest.id != exclude_id)
    return query.first() is not None

@leaves_bp.get("")
@jwt_required()
def list_leaves():
    claims = get_jwt()
    user_id = int(get_jwt_identity())
    role = claims.get("role")
    status = request.args.get("status", "")
    employee_id = request.args.get("employee_id", "")
    start_date = request.args.get("start_date", "")
    end_date = request.args.get("end_date", "")
    if employee_id:
        try:
            employee_id = int(employee_id)
            if employee_id < 1:
                raise ValueError
        except ValueError:
            return error("Employee ID must be a positive integer.", 400)
    key = f"leaves:{role}:{user_id}:{status}:{employee_id}:{start_date}:{end_date}"
    cached = cache.get(key)
    if cached is not None:
        current_app.logger.info("Leave list cache hit actor_id=%s", user_id)
        return jsonify({"success": True, "leaves": cached, "cached": True})
    query = LeaveRequest.query.join(Employee)
    if role != "Admin":
        query = query.filter(LeaveRequest.employee_id == user_id)
    elif employee_id:
        query = query.filter(LeaveRequest.employee_id == employee_id)
    if status:
        if status not in {"Pending", "Approved", "Rejected"}:
            return error("Invalid status filter.", 400)
        query = query.filter(LeaveRequest.status == status)
    try:
        parsed_start_date = date.fromisoformat(start_date) if start_date else None
        parsed_end_date = date.fromisoformat(end_date) if end_date else None
    except ValueError:
        return error("Filter dates must use YYYY-MM-DD format.", 400)
    if parsed_start_date and parsed_end_date and parsed_end_date < parsed_start_date:
        return error("End date cannot be before start date.", 400)
    if parsed_start_date:
        query = query.filter(LeaveRequest.start_date >= parsed_start_date)
    if parsed_end_date:
        query = query.filter(LeaveRequest.end_date <= parsed_end_date)
    rows = [item.to_dict(include_employee=(role == "Admin")) for item in query.order_by(LeaveRequest.created_at.desc()).all()]
    cache.set(key, rows, timeout=30)
    current_app.logger.info("Leave list cache miss actor_id=%s", user_id)
    return jsonify({"success": True, "leaves": rows, "cached": False})

@leaves_bp.post("")
@roles_required("Employee")
def create_leave():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error("Request body must be a JSON object.", 400)
    forbidden = {"status", "admin_comment", "employee_id"} & set(data)
    if forbidden:
        return error("Employee cannot set status, admin comment or employee ID.", 403)
    try:
        values = parse_fields(data, creating=True)
    except ValueError as exc:
        return error(str(exc), 400)
    user_id = int(get_jwt_identity())
    if has_conflicting_leave(user_id, values["start_date"], values["end_date"]):
        return error(
            "You already have a pending or approved leave request that overlaps these dates.",
            409,
        )
    leave = LeaveRequest(employee_id=user_id, **values)
    db.session.add(leave)
    db.session.commit()
    invalidate_leave_cache()
    current_app.logger.info("Leave created request_id=%s actor_id=%s", leave.id, user_id)
    return jsonify({"success": True, "leave": leave.to_dict()}), 201

@leaves_bp.get("/<int:leave_id>")
@jwt_required()
def get_leave(leave_id):
    leave = db.session.get(LeaveRequest, leave_id)
    if not leave:
        return error("Leave request not found.", 404)
    user_id = int(get_jwt_identity())
    if get_jwt().get("role") != "Admin" and leave.employee_id != user_id:
        current_app.logger.warning("Ownership denied request_id=%s actor_id=%s", leave_id, user_id)
        return error("Leave request not found.", 404)
    return jsonify({"success": True, "leave": leave.to_dict(include_employee=get_jwt().get("role") == "Admin")})

@leaves_bp.route("/<int:leave_id>", methods=["PUT", "PATCH"])
@roles_required("Employee")
def update_leave(leave_id):
    leave = db.session.get(LeaveRequest, leave_id)
    user_id = int(get_jwt_identity())
    if leave and leave.employee_id != user_id:
        current_app.logger.warning("Ownership denied request_id=%s actor_id=%s", leave_id, user_id)
        return error("Leave request not found.", 404)
    if not leave:
        return error("Leave request not found.", 404)
    if leave.status != "Pending":
        return error("Only pending requests can be edited.", 400)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error("Request body must be a JSON object.", 400)
    if {"status", "admin_comment", "employee_id"} & set(data):
        return error("Status, admin comment and employee ID cannot be changed here.", 403)
    try:
        values = parse_fields(data)
    except ValueError as exc:
        return error(str(exc), 400)
    start_date = values.get("start_date", leave.start_date)
    end_date = values.get("end_date", leave.end_date)
    if end_date < start_date:
        return error("End date cannot be before start date.", 400)
    if has_conflicting_leave(user_id, start_date, end_date, exclude_id=leave.id):
        return error(
            "You already have a pending or approved leave request that overlaps these dates.",
            409,
        )
    for field, value in values.items():
        setattr(leave, field, value)
    db.session.commit()
    invalidate_leave_cache()
    current_app.logger.info("Leave updated request_id=%s actor_id=%s", leave.id, user_id)
    return jsonify({"success": True, "leave": leave.to_dict()})

@leaves_bp.delete("/<int:leave_id>")
@roles_required("Employee")
def delete_leave(leave_id):
    leave = db.session.get(LeaveRequest, leave_id)
    user_id = int(get_jwt_identity())
    if leave and leave.employee_id != user_id:
        current_app.logger.warning("Ownership denied request_id=%s actor_id=%s", leave_id, user_id)
        return error("Leave request not found.", 404)
    if not leave:
        return error("Leave request not found.", 404)
    if leave.status != "Pending":
        return error("Only pending requests can be cancelled.", 400)
    db.session.delete(leave)
    db.session.commit()
    invalidate_leave_cache()
    current_app.logger.info("Leave cancelled request_id=%s actor_id=%s", leave_id, user_id)
    return jsonify({"success": True, "message": "Leave request cancelled."})

@leaves_bp.patch("/<int:leave_id>/decision")
@roles_required("Admin")
def decide_leave(leave_id):
    leave = db.session.get(LeaveRequest, leave_id)
    if not leave:
        return error("Leave request not found.", 404)
    if leave.status != "Pending":
        return error("Only pending requests can be decided.", 400)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error("Request body must be a JSON object.", 400)
    status = data.get("status")
    comment = data.get("admin_comment", "")
    if status not in {"Approved", "Rejected"}:
        return error("Decision must be Approved or Rejected.", 400)
    if not isinstance(comment, str) or len(comment) > 500:
        return error("Admin comment must be 500 characters or fewer.", 400)
    leave.status = status
    leave.admin_comment = comment.strip() or None
    db.session.commit()
    invalidate_leave_cache()
    current_app.logger.info("Leave %s request_id=%s actor_id=%s", status.lower(), leave.id, int(get_jwt_identity()))
    return jsonify({"success": True, "leave": leave.to_dict(include_employee=True)})

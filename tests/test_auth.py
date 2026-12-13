import pytest
from api_app.app import create_app

def test_valid_login_returns_token_and_user(api_client):
    response = api_client.post("/api/auth/login", json={"email":"one@test.com","password":"Employee123!"})
    assert response.status_code == 200
    assert response.json["user"]["role"] == "Employee"
    assert response.json["access_token"]

def test_invalid_login_is_rejected(api_client):
    response = api_client.post("/api/auth/login", json={"email":"one@test.com","password":"wrong"})
    assert response.status_code == 401
    assert "access_token" not in response.json

def test_me_requires_authentication(api_client):
    response = api_client.get("/api/auth/me")
    assert response.status_code == 401
    assert response.json == {
        "success": False, "message": "Authentication is required."
    }

def test_login_rejects_non_object_json(api_client):
    response = api_client.post("/api/auth/login", json=["not", "an", "object"])

    assert response.status_code == 400
    assert response.json["message"] == "Request body must be a JSON object."

def test_invalid_bearer_token_returns_safe_json(api_client):
    response = api_client.get(
        "/api/auth/me", headers={"Authorization": "Bearer invalid-token"}
    )

    assert response.status_code == 401
    assert response.json["success"] is False
    assert "message" in response.json

def test_api_requires_configured_jwt_secret():
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        create_app({"JWT_SECRET_KEY": None})

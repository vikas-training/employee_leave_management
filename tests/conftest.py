import pytest
from api_app.app import create_app as create_api_app, db as api_db
from api_app.app.models import Employee, LeaveRequest
from client_app.app import create_app as create_client_app

@pytest.fixture
def api_app(tmp_path):
    app = create_api_app({
        "TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://",
        "JWT_SECRET_KEY": "test-secret-for-jwt-signing-at-least-thirty-two-characters",
        "CACHE_TYPE": "SimpleCache",
        "LOG_FILE": str(tmp_path / "api-test.log")
    })
    with app.app_context():
        api_db.create_all()
        admin = Employee(full_name="Admin User", email="admin@test.com", role="Admin")
        admin.set_password("Admin123!")
        employee = Employee(full_name="Employee One", email="one@test.com", role="Employee")
        employee.set_password("Employee123!")
        other = Employee(full_name="Employee Two", email="two@test.com", role="Employee")
        other.set_password("Employee123!")
        api_db.session.add_all([admin, employee, other])
        api_db.session.commit()
        yield app
        api_db.session.remove()
        api_db.drop_all()

@pytest.fixture
def api_client(api_app):
    return api_app.test_client()

def token_for(client, email, password):
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    return response.get_json()["access_token"]

@pytest.fixture
def employee_token(api_client):
    return token_for(api_client, "one@test.com", "Employee123!")

@pytest.fixture
def admin_token(api_client):
    return token_for(api_client, "admin@test.com", "Admin123!")

@pytest.fixture
def employee_headers(employee_token):
    return {"Authorization": f"Bearer {employee_token}"}

@pytest.fixture
def admin_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}

@pytest.fixture
def leave_id(api_client, employee_headers):
    response = api_client.post("/api/leaves", headers=employee_headers, json={
        "leave_type":"Casual", "start_date":"2026-12-20",
        "end_date":"2026-12-21", "reason":"Family event"
    })
    return response.get_json()["leave"]["id"]

@pytest.fixture
def client_app(tmp_path):
    app = create_client_app({
        "TESTING": True, "SECRET_KEY": "client-test-secret-for-sessions-at-least-32-chars",
        "SESSION_FILE_DIR": str(tmp_path / "sessions"),
        "API_BASE_URL": "http://api.test", "LOG_FILE": str(tmp_path / "client-test.log")
    })
    return app

@pytest.fixture
def client(client_app):
    return client_app.test_client()

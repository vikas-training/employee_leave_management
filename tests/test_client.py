import pytest
from client_app.app import create_app as create_client_app

def test_protected_dashboard_redirects_when_logged_out(client):
    response = client.get("/dashboard")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]

def test_login_page_is_available(client):
    response = client.get("/login")
    assert response.status_code == 200
    assert b"Employee sign in" in response.data

def test_client_login_reports_api_unavailable(client):
    response = client.post("/client/login", json={"email":"a@b.com","password":"x"})
    assert response.status_code == 503
    assert response.json["success"] is False

def test_successful_client_login_keeps_token_server_side(client, monkeypatch):
    class FakeResponse:
        status_code = 200
        ok = True

        def json(self):
            return {
                "access_token": "private-api-token",
                "user": {"id": 2, "full_name": "Employee", "role": "Employee"}
            }

    monkeypatch.setattr("client_app.app.requests.request", lambda *args, **kwargs: FakeResponse())
    with client:
        response = client.post("/client/login", json={
            "email": "employee@example.com", "password": "Employee123!"
        })

        assert response.status_code == 200
        assert "access_token" not in response.json
        with client.session_transaction() as session:
            assert session["api_token"] == "private-api-token"
            assert session["user"]["role"] == "Employee"

def test_logout_clears_client_session(client):
    with client:
        with client.session_transaction() as session:
            session["api_token"] = "private-api-token"
            session["csrf_token"] = "csrf-token"

        response = client.post(
            "/client/logout", headers={"X-CSRF-Token": "csrf-token"}
        )

        assert response.status_code == 200
        with client.session_transaction() as session:
            assert not session

def test_client_requires_configured_session_secret():
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_client_app({"SECRET_KEY": None})

def test_admin_dashboard_has_employee_and_date_filters(client_app):
    with client_app.test_client() as client:
        with client.session_transaction() as session:
            session["api_token"] = "test-token"
            session["user"] = {"id": 1, "role": "Admin", "full_name": "Admin"}

        response = client.get("/dashboard")

    assert response.status_code == 200
    assert b'Employee ID' in response.data
    assert b'From start date' in response.data
    assert b'Through end date' in response.data
    assert b'View history' in response.data
    assert b"'/employees/'+item.employee_id+'/history'" in response.data
    assert b'class="summary-card summary-filter text-decoration-none"' in response.data
    assert b'href="/requests?status=Pending"' in response.data
    assert b'href="/requests?status=Approved"' in response.data
    assert b'href="/requests?status=Rejected"' in response.data

def test_employee_dashboard_links_to_separate_edit_page(client_app):
    with client_app.test_client() as client:
        with client.session_transaction() as session:
            session["api_token"] = "test-token"
            session["user"] = {"id": 2, "role": "Employee", "full_name": "Employee"}

        response = client.get("/dashboard")

    assert response.status_code == 200
    assert b"'/leaves/'+item.id+'/edit'" in response.data

def test_requests_page_shows_status_filtered_results(client_app, monkeypatch):
    class FakeResponse:
        status_code = 200
        ok = True

        def json(self):
            return {"leaves": [{
                "id": 5, "employee_id": 2, "employee_name": "Employee",
                "leave_type": "Annual", "start_date": "2026-12-20",
                "end_date": "2026-12-21", "reason": "Family event",
                "admin_comment": None, "status": "Pending"
            }]}

    def fake_request(method, url, **kwargs):
        assert method == "GET"
        assert url.endswith("/api/leaves")
        assert kwargs["params"] == {"status": "Pending"}
        return FakeResponse()

    monkeypatch.setattr("client_app.app.requests.request", fake_request)
    with client_app.test_client() as client:
        with client.session_transaction() as session:
            session["api_token"] = "test-token"
            session["csrf_token"] = "csrf-token"
            session["user"] = {"id": 2, "role": "Employee", "full_name": "Employee"}

        response = client.get("/requests?status=Pending")

    assert response.status_code == 200
    assert b'Pending leave requests' in response.data
    assert b'Family event' in response.data
    assert b'/leaves/5/edit' in response.data

def test_admin_requests_page_shows_employee_details(client_app, monkeypatch):
    class FakeResponse:
        status_code = 200
        ok = True

        def json(self):
            return {"leaves": [{
                "id": 8, "employee_id": 12, "employee_name": "Employee One",
                "leave_type": "Annual", "start_date": "2026-12-20",
                "end_date": "2026-12-21", "reason": "Family event",
                "admin_comment": None, "status": "Pending"
            }]}

    def fake_request(method, url, **kwargs):
        assert method == "GET"
        assert kwargs["params"] == {"status": "Pending"}
        return FakeResponse()

    monkeypatch.setattr("client_app.app.requests.request", fake_request)
    with client_app.test_client() as client:
        with client.session_transaction() as session:
            session["api_token"] = "admin-token"
            session["csrf_token"] = "csrf-token"
            session["user"] = {"id": 1, "role": "Admin", "full_name": "Admin"}

        response = client.get("/requests?status=Pending")

    assert response.status_code == 200
    assert b'Employee ID' in response.data
    assert b'Employee One' in response.data
    assert b'/leaves/8/decision' in response.data

def test_requests_page_rejects_unknown_status(client_app):
    with client_app.test_client() as client:
        with client.session_transaction() as session:
            session["api_token"] = "test-token"
            session["user"] = {"id": 2, "role": "Employee", "full_name": "Employee"}

        response = client.get("/requests?status=Unknown")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/dashboard")

def test_admin_employee_history_page_loads_request_list(client_app, monkeypatch):
    class FakeResponse:
        status_code = 200
        ok = True

        def json(self):
            return {"leaves": [{
                "id": 8, "employee_id": 12, "employee_name": "Employee One",
                "leave_type": "Annual", "start_date": "2026-12-20",
                "end_date": "2026-12-21", "reason": "Family event",
                "admin_comment": None, "status": "Approved"
            }]}

    def fake_request(method, url, **kwargs):
        assert method == "GET"
        assert url.endswith("/api/leaves")
        assert kwargs["params"] == {"employee_id": 12, "status": "Approved"}
        return FakeResponse()

    monkeypatch.setattr("client_app.app.requests.request", fake_request)
    with client_app.test_client() as client:
        with client.session_transaction() as session:
            session["api_token"] = "admin-token"
            session["user"] = {"id": 1, "role": "Admin", "full_name": "Admin"}

        response = client.get("/employees/12/history?status=Approved")

    assert response.status_code == 200
    assert b'Employee One leave history' in response.data
    assert b'Family event' in response.data
    assert b'Approved' in response.data

def test_employee_history_requires_admin(client_app):
    with client_app.test_client() as client:
        with client.session_transaction() as session:
            session["api_token"] = "employee-token"
            session["user"] = {"id": 2, "role": "Employee", "full_name": "Employee"}

        response = client.get("/employees/12/history")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/dashboard")

def test_employee_history_requires_login(client):
    response = client.get("/employees/12/history")

    assert response.status_code == 302
    assert "/login" in response.headers["Location"]

def test_admin_decision_page_loads_pending_request(client_app, monkeypatch):
    class FakeResponse:
        status_code = 200
        ok = True

        def json(self):
            return {"leave": {
                "id": 8, "employee_name": "Employee One", "leave_type": "Annual",
                "start_date": "2026-12-20", "end_date": "2026-12-21",
                "reason": "Family event", "status": "Pending"
            }}

    monkeypatch.setattr(
        "client_app.app.requests.request",
        lambda *args, **kwargs: FakeResponse(),
    )
    with client_app.test_client() as client:
        with client.session_transaction() as session:
            session["api_token"] = "admin-token"
            session["user"] = {"id": 1, "role": "Admin", "full_name": "Admin"}

        response = client.get("/leaves/8/decision")

    assert response.status_code == 200
    assert b'Review leave request' in response.data
    assert b'Approve request' in response.data
    assert b'Reject request' in response.data
    assert b'Family event' in response.data

def test_decision_page_requires_admin(client_app):
    with client_app.test_client() as client:
        with client.session_transaction() as session:
            session["api_token"] = "employee-token"
            session["user"] = {"id": 2, "role": "Employee", "full_name": "Employee"}

        response = client.get("/leaves/8/decision")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/dashboard")

def test_decision_page_requires_login(client):
    response = client.get("/leaves/8/decision")

    assert response.status_code == 302
    assert "/login" in response.headers["Location"]

def test_edit_page_requires_login(client):
    response = client.get("/leaves/1/edit")

    assert response.status_code == 302
    assert "/login" in response.headers["Location"]

def test_edit_page_is_only_available_to_employees(client_app):
    with client_app.test_client() as client:
        with client.session_transaction() as session:
            session["api_token"] = "test-token"
            session["user"] = {"id": 1, "role": "Admin", "full_name": "Admin"}

        response = client.get("/leaves/1/edit")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/dashboard")

def test_employee_edit_page_loads_request_values(client_app, monkeypatch):
    class FakeResponse:
        status_code = 200
        ok = True

        def json(self):
            return {"leave": {
                "id": 7, "leave_type": "Annual", "start_date": "2026-12-20",
                "end_date": "2026-12-21", "reason": "Family event", "status": "Pending"
            }}

    def fake_request(method, url, **kwargs):
        assert method == "GET"
        assert url.endswith("/api/leaves/7")
        return FakeResponse()

    monkeypatch.setattr("client_app.app.requests.request", fake_request)
    with client_app.test_client() as client:
        with client.session_transaction() as session:
            session["api_token"] = "test-token"
            session["csrf_token"] = "csrf-token"
            session["user"] = {"id": 2, "role": "Employee", "full_name": "Employee"}

        response = client.get("/leaves/7/edit")

    assert response.status_code == 200
    assert b'Edit leave request' in response.data
    assert b'value="2026-12-20"' in response.data
    assert b'Family event' in response.data

def test_employee_edit_update_uses_csrf_protected_ajax_route(client_app, monkeypatch):
    class FakeResponse:
        status_code = 200
        ok = True
        content = b'{"success":true}'

        def json(self):
            return {"success": True}

    def fake_request(method, url, **kwargs):
        assert method == "PATCH"
        assert url.endswith("/api/leaves/7")
        assert kwargs["json"] == {
            "leave_type": "Sick", "start_date": "2026-12-22",
            "end_date": "2026-12-22", "reason": "Updated reason"
        }
        return FakeResponse()

    monkeypatch.setattr("client_app.app.requests.request", fake_request)
    with client_app.test_client() as client:
        with client.session_transaction() as session:
            session["api_token"] = "test-token"
            session["csrf_token"] = "csrf-token"
            session["user"] = {"id": 2, "role": "Employee", "full_name": "Employee"}

        response = client.patch("/client/leaves/7", headers={
            "X-CSRF-Token": "csrf-token"
        }, json={
            "leave_type": "Sick",
            "start_date": "2026-12-22", "end_date": "2026-12-22",
            "reason": "Updated reason"
        })

    assert response.status_code == 200
    assert response.json["success"] is True

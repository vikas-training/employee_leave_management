def test_employee_cannot_read_another_employees_request(api_client, employee_headers, admin_headers, leave_id):
    other = api_client.post("/api/leaves", headers=admin_headers, json={
        "leave_type":"Casual","start_date":"2026-12-20","end_date":"2026-12-20","reason":"Admin cannot create as employee"
    })
    assert other.status_code == 403
    # The second employee's record is created through a separate authenticated login.
    login = api_client.post("/api/auth/login", json={"email":"two@test.com","password":"Employee123!"})
    headers = {"Authorization": "Bearer " + login.json["access_token"]}
    created = api_client.post("/api/leaves", headers=headers, json={
        "leave_type":"Casual","start_date":"2026-12-20","end_date":"2026-12-20","reason":"Other employee"
    })
    other_id = created.json["leave"]["id"]
    denied = api_client.get(f"/api/leaves/{other_id}", headers=employee_headers)
    assert denied.status_code == 404

def test_employee_cannot_decide_request(api_client, employee_headers, leave_id):
    response = api_client.patch(f"/api/leaves/{leave_id}/decision", headers=employee_headers, json={"status":"Approved"})
    assert response.status_code == 403

def test_admin_can_approve_pending_request(api_client, admin_headers, leave_id):
    response = api_client.patch(f"/api/leaves/{leave_id}/decision", headers=admin_headers, json={"status":"Approved","admin_comment":"Enjoy"})
    assert response.status_code == 200
    assert response.json["leave"]["status"] == "Approved"
    assert response.json["leave"]["admin_comment"] == "Enjoy"

def test_admin_cannot_decide_already_decided_request(api_client, admin_headers, leave_id):
    api_client.patch(f"/api/leaves/{leave_id}/decision", headers=admin_headers, json={"status":"Rejected"})
    second = api_client.patch(f"/api/leaves/{leave_id}/decision", headers=admin_headers, json={"status":"Approved"})
    assert second.status_code == 400

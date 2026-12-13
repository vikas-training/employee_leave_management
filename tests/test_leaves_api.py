def test_employee_creates_leave(api_client, employee_headers):
    response = api_client.post("/api/leaves", headers=employee_headers, json={
        "leave_type":"Annual","start_date":"2026-12-22","end_date":"2026-12-24","reason":"Trip"
    })
    assert response.status_code == 201
    assert response.json["leave"]["status"] == "Pending"

def test_employee_lists_own_requests(api_client, employee_headers, leave_id):
    response = api_client.get("/api/leaves", headers=employee_headers)
    assert response.status_code == 200
    assert len(response.json["leaves"]) == 1
    assert response.json["leaves"][0]["id"] == leave_id

def test_missing_fields_are_rejected(api_client, employee_headers):
    response = api_client.post("/api/leaves", headers=employee_headers, json={"leave_type":"Casual"})
    assert response.status_code == 400

def test_create_rejects_non_object_json(api_client, employee_headers):
    response = api_client.post("/api/leaves", headers=employee_headers, json=["not", "an", "object"])

    assert response.status_code == 400
    assert response.json["message"] == "Request body must be a JSON object."

def test_invalid_date_range_is_rejected(api_client, employee_headers):
    response = api_client.post("/api/leaves", headers=employee_headers, json={
        "leave_type":"Casual","start_date":"2026-12-25","end_date":"2026-12-20","reason":"Invalid range"
    })
    assert response.status_code == 400

def test_past_start_date_is_rejected(api_client, employee_headers):
    response = api_client.post("/api/leaves", headers=employee_headers, json={
        "leave_type":"Annual","start_date":"2020-01-01","end_date":"2020-01-02","reason":"Past trip"
    })

    assert response.status_code == 400
    assert response.json["message"] == "Start date cannot be in the past."

def test_past_end_date_is_rejected(api_client, employee_headers):
    response = api_client.post("/api/leaves", headers=employee_headers, json={
        "leave_type":"Annual","start_date":"2020-01-01","end_date":"2020-01-01","reason":"Past trip"
    })

    assert response.status_code == 400
    assert response.json["message"] == "Start date cannot be in the past."

def test_employee_cannot_supply_status(api_client, employee_headers):
    response = api_client.post("/api/leaves", headers=employee_headers, json={
        "leave_type":"Casual","start_date":"2026-12-20","end_date":"2026-12-20",
        "reason":"Test","status":"Approved"
    })
    assert response.status_code == 403

def test_employee_can_update_pending_request(api_client, employee_headers, leave_id):
    response = api_client.patch(f"/api/leaves/{leave_id}", headers=employee_headers, json={"reason":"Updated reason"})
    assert response.status_code == 200
    assert response.json["leave"]["reason"] == "Updated reason"

def test_employee_cannot_create_overlapping_active_leave(api_client, employee_headers, leave_id):
    response = api_client.post("/api/leaves", headers=employee_headers, json={
        "leave_type":"Annual","start_date":"2026-12-21","end_date":"2026-12-22","reason":"Overlapping trip"
    })

    assert response.status_code == 409
    assert "overlaps these dates" in response.json["message"]

def test_employee_can_edit_pending_leave_to_non_overlapping_dates(api_client, employee_headers, leave_id):
    response = api_client.patch(f"/api/leaves/{leave_id}", headers=employee_headers, json={
        "start_date":"2026-12-22","end_date":"2026-12-23"
    })

    assert response.status_code == 200
    assert response.json["leave"]["start_date"] == "2026-12-22"
    assert response.json["leave"]["end_date"] == "2026-12-23"

def test_employee_cannot_edit_leave_into_an_overlap(api_client, employee_headers, leave_id):
    second = api_client.post("/api/leaves", headers=employee_headers, json={
        "leave_type":"Annual","start_date":"2026-12-25","end_date":"2026-12-26","reason":"Second trip"
    })
    second_id = second.json["leave"]["id"]

    response = api_client.patch(f"/api/leaves/{leave_id}", headers=employee_headers, json={
        "start_date":"2026-12-25","end_date":"2026-12-25"
    })

    assert response.status_code == 409
    assert "overlaps these dates" in response.json["message"]
    unchanged = api_client.get(f"/api/leaves/{leave_id}", headers=employee_headers)
    assert unchanged.json["leave"]["start_date"] == "2026-12-20"
    assert api_client.get(f"/api/leaves/{second_id}", headers=employee_headers).status_code == 200

def test_employee_edit_validates_resulting_date_range(api_client, employee_headers, leave_id):
    response = api_client.patch(f"/api/leaves/{leave_id}", headers=employee_headers, json={
        "start_date":"2026-12-22"
    })

    assert response.status_code == 400
    assert response.json["message"] == "End date cannot be before start date."

def test_employee_cannot_edit_pending_leave_to_past_dates(api_client, employee_headers, leave_id):
    response = api_client.patch(f"/api/leaves/{leave_id}", headers=employee_headers, json={
        "start_date":"2020-01-01","end_date":"2020-01-02"
    })

    assert response.status_code == 400
    assert response.json["message"] == "Start date cannot be in the past."

def test_employee_can_cancel_pending_request(api_client, employee_headers, leave_id):
    response = api_client.delete(f"/api/leaves/{leave_id}", headers=employee_headers)
    assert response.status_code == 200
    assert api_client.get(f"/api/leaves/{leave_id}", headers=employee_headers).status_code == 404

def test_admin_filters_leaves_by_employee_id(api_client, admin_headers, employee_headers, leave_id):
    employee_id = api_client.get("/api/auth/me", headers=employee_headers).json["user"]["id"]
    response = api_client.get(
        "/api/leaves", headers=admin_headers, query_string={"employee_id": employee_id}
    )

    assert response.status_code == 200
    assert [leave["id"] for leave in response.json["leaves"]] == [leave_id]
    assert response.json["leaves"][0]["employee_id"] == employee_id

def test_admin_filters_leaves_by_date_range(api_client, admin_headers, employee_headers, leave_id):
    response = api_client.get(
        "/api/leaves",
        headers=admin_headers,
        query_string={"start_date": "2026-12-20", "end_date": "2026-12-21"},
    )

    assert response.status_code == 200
    assert [leave["id"] for leave in response.json["leaves"]] == [leave_id]

def test_invalid_employee_id_filter_is_rejected(api_client, admin_headers):
    response = api_client.get(
        "/api/leaves", headers=admin_headers, query_string={"employee_id": "not-an-id"}
    )

    assert response.status_code == 400
    assert response.json["message"] == "Employee ID must be a positive integer."

def test_invalid_date_range_filter_is_rejected(api_client, admin_headers):
    response = api_client.get(
        "/api/leaves",
        headers=admin_headers,
        query_string={"start_date": "2026-12-22", "end_date": "2026-12-21"},
    )

    assert response.status_code == 400
    assert response.json["message"] == "End date cannot be before start date."

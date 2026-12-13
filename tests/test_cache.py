def test_cache_read_and_invalidation_after_create(api_client, employee_headers):
    first = api_client.get("/api/leaves", headers=employee_headers)
    assert first.json["cached"] is False
    second = api_client.get("/api/leaves", headers=employee_headers)
    assert second.json["cached"] is True
    created = api_client.post("/api/leaves", headers=employee_headers, json={
        "leave_type":"Sick","start_date":"2026-12-20","end_date":"2026-12-20","reason":"Not feeling well"
    })
    assert created.status_code == 201
    refreshed = api_client.get("/api/leaves", headers=employee_headers)
    assert refreshed.json["cached"] is False
    assert len(refreshed.json["leaves"]) == 1

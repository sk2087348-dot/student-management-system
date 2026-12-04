"""Integration and security tests for the Student Management Flask API."""

import mysql.connector


SAMPLE_STUDENT = {
    "name": "Test Student Alpha",
    "age": 20,
    "gender": "Male",
    "city": "Lahore",
    "department": "Artificial Intelligence",
}


def test_health_and_home_page(client):
    home_res = client.get("/")
    assert home_res.status_code == 200
    assert b"Student Management System" in home_res.data
    assert home_res.headers.get("X-Content-Type-Options") == "nosniff"
    assert home_res.headers.get("X-Frame-Options") == "SAMEORIGIN"

    health_res = client.get("/api/health")
    assert health_res.status_code == 200
    assert health_res.get_json() == {"status": "ok", "database": "connected"}


def test_full_crud_lifecycle(client):
    # 1. Empty list initially
    res = client.get("/api/students")
    assert res.status_code == 200
    assert res.get_json() == []

    # 2. Add student
    add_res = client.post("/api/students", json=SAMPLE_STUDENT)
    assert add_res.status_code == 201
    add_data = add_res.get_json()
    assert add_data["success"] is True
    student_id = add_data["student_id"]
    assert isinstance(student_id, int)

    # 3. View all students & stats
    list_res = client.get("/api/students")
    assert list_res.status_code == 200
    students = list_res.get_json()
    assert len(students) == 1
    assert students[0]["name"] == "Test Student Alpha"

    stats_res = client.get("/api/students/stats")
    assert stats_res.status_code == 200
    assert stats_res.get_json() == {
        "total": 1,
        "male": 1,
        "female": 0,
        "other": 0,
        "departments": 1,
    }

    # 4. Search by ID and by Name
    by_id_res = client.get(f"/api/students/{student_id}")
    assert by_id_res.status_code == 200
    assert by_id_res.get_json()["student_id"] == student_id

    by_name_res = client.get("/api/students/search?name=Alpha")
    assert by_name_res.status_code == 200
    assert len(by_name_res.get_json()) == 1

    # 5. Update student (including submitting unchanged data -> still 200)
    updated_payload = {
        "name": "Test Student Beta",
        "age": 22,
        "gender": "Female",
        "city": "Islamabad",
        "department": "Computer Science",
    }
    put_res = client.put(f"/api/students/{student_id}", json=updated_payload)
    assert put_res.status_code == 200
    assert put_res.get_json()["success"] is True

    same_put_res = client.put(f"/api/students/{student_id}", json=updated_payload)
    assert same_put_res.status_code == 200

    # 6. Delete student
    del_res = client.delete(f"/api/students/{student_id}")
    assert del_res.status_code == 200
    assert del_res.get_json()["success"] is True

    # Confirm deleted
    missing_res = client.get(f"/api/students/{student_id}")
    assert missing_res.status_code == 404


def test_duplicate_student_id_rejected(client):
    payload = dict(SAMPLE_STUDENT, student_id=999)
    first = client.post("/api/students", json=payload)
    assert first.status_code == 201

    duplicate = client.post("/api/students", json=payload)
    assert duplicate.status_code == 409
    assert duplicate.get_json()["success"] is False
    assert "already exists" in duplicate.get_json()["message"].lower()


def test_invalid_inputs_and_empty_payloads(client):
    # Empty body / non-JSON body
    res_empty = client.post("/api/students", data="not json", content_type="text/plain")
    assert res_empty.status_code == 400

    # Missing fields
    res_missing = client.post("/api/students", json={"name": "Test User"})
    assert res_missing.status_code == 400

    # Invalid age
    bad_age = dict(SAMPLE_STUDENT, age=3)
    assert client.post("/api/students", json=bad_age).status_code == 400

    # Boolean age rejected
    bool_age = dict(SAMPLE_STUDENT, age=True)
    assert client.post("/api/students", json=bool_age).status_code == 400

    # XSS / HTML script injection in name rejected
    xss_name = dict(SAMPLE_STUDENT, name="<script>alert(1)</script>")
    assert client.post("/api/students", json=xss_name).status_code == 400

    # Invalid gender
    bad_gender = dict(SAMPLE_STUDENT, gender="Invalid")
    assert client.post("/api/students", json=bad_gender).status_code == 400

    # Empty search query
    assert client.get("/api/students/search?name=").status_code == 400


def test_search_like_wildcards_are_escaped(client):
    client.post("/api/students", json=SAMPLE_STUDENT)
    res = client.get("/api/students/search?name=%25")
    assert res.status_code == 200
    assert res.get_json() == []


def test_not_found_and_method_errors(client):
    assert client.get("/api/students/999999").status_code == 404
    assert client.put("/api/students/999999", json=SAMPLE_STUDENT).status_code == 404
    assert client.delete("/api/students/999999").status_code == 404
    assert client.get("/api/nonexistent").status_code == 404
    assert client.patch("/api/students").status_code == 405


def test_database_connection_failure_does_not_leak_details(client, monkeypatch):
    def fake_connect(*_args, **_kwargs):
        raise mysql.connector.InterfaceError(
            "2003: Can't connect to secret-internal-host with password XYZ"
        )

    monkeypatch.setattr("app.get_connection", fake_connect)

    res = client.get("/api/students")
    assert res.status_code == 503
    body = res.get_json()
    assert body["success"] is False
    assert "secret-internal-host" not in body["message"]
    assert "XYZ" not in body["message"]

    health = client.get("/api/health")
    assert health.status_code == 503


def test_authentication_and_csrf_protection(auth_client):
    # Unauthenticated access is blocked
    unauth = auth_client.get("/api/students")
    assert unauth.status_code == 401

    # Fetch CSRF token
    status_res = auth_client.get("/api/auth/status")
    assert status_res.status_code == 200
    status_data = status_res.get_json()
    assert status_data["auth_enabled"] is True
    assert status_data["authenticated"] is False
    csrf = status_data["csrf_token"]

    # Login without CSRF fails
    no_csrf_login = auth_client.post(
        "/api/auth/login",
        json={"username": "admin_test", "password": "StrongPass!2026"},
    )
    assert no_csrf_login.status_code == 403

    # Login with wrong password fails
    bad_login = auth_client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": csrf},
        json={"username": "admin_test", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    # Login with valid credentials succeeds
    good_login = auth_client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": csrf},
        json={"username": "admin_test", "password": "StrongPass!2026"},
    )
    assert good_login.status_code == 200
    new_csrf = good_login.get_json()["csrf_token"]

    # Authenticated POST without CSRF fails with 403
    no_csrf_post = auth_client.post("/api/students", json=SAMPLE_STUDENT)
    assert no_csrf_post.status_code == 403

    # Authenticated POST with valid CSRF succeeds
    valid_post = auth_client.post(
        "/api/students",
        headers={"X-CSRF-Token": new_csrf},
        json=SAMPLE_STUDENT,
    )
    assert valid_post.status_code == 201

    # Logout clears session
    logout_res = auth_client.post(
        "/api/auth/logout",
        headers={"X-CSRF-Token": new_csrf},
    )
    assert logout_res.status_code == 200
    assert auth_client.get("/api/students").status_code == 401

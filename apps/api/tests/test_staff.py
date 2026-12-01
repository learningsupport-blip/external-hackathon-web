from tests.test_core import login


def test_an_invited_editor_sets_a_password_and_keeps_that_role(client):
    login(client, "admin@hackhub.test")
    invited = client.post("/api/v1/admin/staff", json={"email": "editor@hackhub.test", "role": "editor"})
    assert invited.status_code == 201, invited.text
    assert invited.json()["has_password"] is False
    client.post("/api/v1/auth/logout")

    unknown = client.post(
        "/api/v1/auth/staff/claim",
        json={"email": "nobody@hackhub.test", "name": "Nobody", "employee_id": "E-1", "password": "Editor1pass"},
    )
    assert unknown.status_code == 403

    claimed = client.post(
        "/api/v1/auth/staff/claim",
        json={"email": "editor@hackhub.test", "name": "Eden Editor", "employee_id": "E-100", "password": "Editor1pass"},
    )
    assert claimed.status_code == 200, claimed.text
    assert claimed.json()["role"] == "editor"
    me = client.get("/api/v1/auth/me")
    assert me.json()["role"] == "editor"
    again = client.post(
        "/api/v1/auth/staff/claim",
        json={"email": "editor@hackhub.test", "name": "Eden Editor", "employee_id": "E-100", "password": "Editor1pass"},
    )
    assert again.status_code == 409


def test_a_super_admin_can_edit_and_delete_staff_but_not_themselves(client):
    admin = login(client, "admin@hackhub.test")
    invited = client.post("/api/v1/admin/staff", json={"email": "comms@hackhub.test", "role": "communicator"})
    assert invited.status_code == 201, invited.text
    staff_id = invited.json()["id"]
    edited = client.patch(f"/api/v1/admin/staff/{staff_id}", json={"role": "editor"})
    assert edited.status_code == 200, edited.text
    assert edited.json()["role"] == "editor"
    denied = client.delete(f"/api/v1/admin/staff/{admin['id']}")
    assert denied.status_code == 404
    removed = client.delete(f"/api/v1/admin/staff/{staff_id}")
    assert removed.status_code == 204
    listed = client.get("/api/v1/admin/staff")
    assert all(item["email"] != "comms@hackhub.test" for item in listed.json())


def test_forgot_password_replaces_the_old_password(client):
    sent = client.post("/api/v1/auth/email/code", json={"email": "student@example.com"})
    code = sent.json()["dev_code"]
    token = client.post("/api/v1/auth/email/confirm", json={"email": "student@example.com", "code": code}).json()["verification_token"]
    created = client.post(
        "/api/v1/auth/register",
        json={
            "email": "student@example.com",
            "verification_token": token,
            "first_name": "Asha",
            "last_name": "Rao",
            "phone_country": "IN",
            "phone": "9876543210",
            "university": "NIAT - Joy University, Tirunelveli",
            "batch": "2025",
            "niat_id": "N25H05F9974",
            "password": "Hackhub1",
        },
    )
    assert created.status_code == 201, created.text
    client.post("/api/v1/auth/logout")

    missing = client.post("/api/v1/auth/password/forgot", json={"email": "missing@example.com"})
    assert missing.status_code == 200, missing.text
    assert missing.json()["dev_code"] is None

    reset_code = client.post("/api/v1/auth/password/forgot", json={"email": "student@example.com"})
    assert reset_code.status_code == 200, reset_code.text
    assert reset_code.json()["dev_code"]
    updated = client.post(
        "/api/v1/auth/password/reset",
        json={"email": "student@example.com", "code": reset_code.json()["dev_code"], "password": "Freshpass2"},
    )
    assert updated.status_code == 200, updated.text
    old = client.post("/api/v1/auth/login", json={"email": "student@example.com", "password": "Hackhub1"})
    assert old.status_code == 401
    fresh = client.post("/api/v1/auth/login", json={"email": "student@example.com", "password": "Freshpass2"})
    assert fresh.status_code == 200, fresh.text

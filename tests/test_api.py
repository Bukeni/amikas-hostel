import os
from pathlib import Path

from fastapi.testclient import TestClient

TEST_DB = Path("/tmp/amikas-hostel-test.db")
TEST_DB.unlink(missing_ok=True)
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB}"
os.environ["ADMIN_PASSWORD"] = "Admin123"
os.environ["CORS_ORIGINS"] = "https://bukeni.github.io"

from backend.app import app


client = TestClient(app)


def login():
    response = client.post("/api/auth/login", json={"username": "admin", "password": "Admin123"})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_seeded_rooms_and_dashboard():
    headers = login()
    rooms = client.get("/api/rooms", headers=headers)
    assert rooms.status_code == 200
    assert len(rooms.json()) == 28

    dashboard = client.get("/api/dashboard", headers=headers)
    assert dashboard.status_code == 200
    assert dashboard.json()["available_rooms"] == 28


def test_health_and_cors():
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    cors = client.options(
        "/api/auth/login",
        headers={
            "Origin": "https://bukeni.github.io",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert cors.status_code == 200


def test_admin_account_management_and_password_change():
    headers = login()
    accounts = client.get("/api/admin/accounts", headers=headers)
    assert accounts.status_code == 200
    assert accounts.json()[0]["username"] == "admin"

    created = client.post(
        "/api/admin/accounts",
        headers=headers,
        json={
            "username": "manager",
            "display_name": "Amikas Manager",
            "password": "Manager123",
        },
    )
    assert created.status_code == 200

    changed = client.post(
        "/api/admin/password/change",
        headers=headers,
        json={"current_password": "Admin123", "new_password": "NewAdmin123"},
    )
    assert changed.status_code == 200

    old_login = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "Admin123"},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "NewAdmin123"},
    )
    assert new_login.status_code == 200

    restored = client.post(
        "/api/admin/password/change",
        headers={"Authorization": f"Bearer {new_login.json()['access_token']}"},
        json={"current_password": "NewAdmin123", "new_password": "Admin123"},
    )
    assert restored.status_code == 200


def test_admit_and_release_tenant():
    headers = login()
    response = client.post(
        "/api/tenants",
        headers=headers,
        json={
            "full_name": "Amina Yusuf",
            "phone": "0712345678",
            "id_number": "12345678",
            "email": "amina@example.com",
            "room_number": "1",
            "move_in_date": "2026-12-18",
            "rent_amount": 10000,
            "terms_accepted": True,
        },
    )
    assert response.status_code == 200
    tenant = response.json()
    assert tenant["room_number"] == "1"
    assert tenant["terms_accepted_at"]

    release = client.post(
        f"/api/tenants/{tenant['id']}/release",
        headers=headers,
        json={"move_out_date": "2027-01-01"},
    )
    assert release.status_code == 200
    assert release.json()["status"] == "released"


def test_create_rent_charge():
    headers = login()
    admitted = client.post(
        "/api/tenants",
        headers=headers,
        json={
            "full_name": "Brian Otieno",
            "phone": "254712345679",
            "id_number": "87654321",
            "email": "",
            "room_number": "2",
            "move_in_date": "2026-12-18",
            "rent_amount": 10000,
            "terms_accepted": True,
        },
    )
    tenant_id = admitted.json()["id"]
    response = client.post(
        "/api/rent-charges",
        headers=headers,
        json={
            "tenant_id": tenant_id,
            "period": "2026-12",
            "amount": 10000,
            "due_date": "2026-12-25",
        },
    )
    assert response.status_code == 200
    assert response.json()["tenant_name"] == "Brian Otieno"


def test_tenant_account_approval_login_and_feedback():
    headers = login()
    admitted = client.post(
        "/api/tenants",
        headers=headers,
        json={
            "full_name": "Grace Muli",
            "phone": "0712345677",
            "id_number": "11223344",
            "email": "grace@example.com",
            "room_number": "3",
            "move_in_date": "2026-12-18",
            "rent_amount": 10000,
            "terms_accepted": True,
        },
    )
    assert admitted.status_code == 200
    tenant_id = admitted.json()["id"]

    registration = client.post(
        "/api/tenant/register",
        json={
            "username": "grace",
            "room_number": "3",
            "id_number": "11223344",
            "phone": "0712345677",
        },
    )
    assert registration.status_code == 403

    approval = client.post(f"/api/admin/tenants/{tenant_id}/approve", headers=headers)
    assert approval.status_code == 200

    registration = client.post(
        "/api/tenant/register",
        json={
            "username": "grace",
            "room_number": "3",
            "id_number": "11223344",
            "phone": "0712345677",
        },
    )
    assert registration.status_code == 200
    tenant_headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
    assert registration.json()["must_change_password"] is True

    tenant_login = client.post(
        "/api/tenant/login",
        json={"username": "grace", "password": "user"},
    )
    assert tenant_login.status_code == 200
    tenant_headers = {"Authorization": f"Bearer {tenant_login.json()['access_token']}"}

    changed = client.post(
        "/api/tenant/password/change",
        headers=tenant_headers,
        json={"current_password": "user", "new_password": "TenantNew123"},
    )
    assert changed.status_code == 200

    tenant_page = client.get("/api/tenant/me", headers=tenant_headers)
    assert tenant_page.status_code == 200
    assert tenant_page.json()["tenant"]["room_number"] == "3"

    terms = client.post("/api/tenant/terms/accept", headers=tenant_headers)
    assert terms.status_code == 200
    assert terms.json()["accepted"] is True

    admin_tenants = client.get("/api/tenants", headers=headers)
    assert admin_tenants.status_code == 200
    assert any(
        item["id"] == tenant_id and item["terms_accepted_at"] is not None
        for item in admin_tenants.json()
    )

    feedback = client.post(
        "/api/tenant/messages",
        headers=tenant_headers,
        json={"kind": "complaint", "subject": "Tap is leaking", "message": "Please repair the bathroom tap."},
    )
    assert feedback.status_code == 200
    assert feedback.json()["room_number"] == "3"

    messages = client.get("/api/admin/messages", headers=headers)
    assert messages.status_code == 200
    assert any(item["subject"] == "Tap is leaking" for item in messages.json())

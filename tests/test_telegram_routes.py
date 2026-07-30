import pytest
from fastapi.testclient import TestClient
from crypto_pulse.api.server import app
from crypto_pulse.db.database import get_db_connection

client = TestClient(app)


def test_telegram_status_endpoint():
    response = client.get("/api/v1/telegram/status")
    assert response.status_code == 200
    data = response.json()
    assert "linked" in data
    assert "otp_code" in data or data["linked"] is True


def test_telegram_generate_link_endpoint():
    response = client.post("/api/v1/telegram/generate-link")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "SUCCESS"
    assert "otp_code" in data
    assert data["otp_code"].startswith("CP-")


def test_telegram_bind_endpoint():
    # First generate link to get valid OTP
    gen_res = client.post("/api/v1/telegram/generate-link")
    otp_code = gen_res.json()["otp_code"]

    # Bind account
    bind_payload = {
        "otp_code": otp_code,
        "chat_id": "987654321",
        "telegram_username": "test_trader"
    }
    response = client.post("/api/v1/telegram/bind", json=bind_payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "SUCCESS"

    # Verify database state
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT telegram_chat_id, telegram_username FROM users WHERE id = 1;")
    row = cursor.fetchone()
    conn.close()

    assert row["telegram_chat_id"] == "987654321"
    assert row["telegram_username"] == "test_trader"

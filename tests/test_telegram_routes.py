import pytest
from fastapi.testclient import TestClient
from crypto_pulse.api.server import app
from crypto_pulse.db.database import get_db_connection
from crypto_pulse.config.settings import settings

client = TestClient(app)


@pytest.fixture()
def user_token():
    """Mint a signed user token for the default user (id=1) via the API key."""
    res = client.post(
        "/api/v1/auth/issue-token",
        json={"user_id": "1", "role": "user"},
        headers={"X-API-Key": settings.api_secret_key},
    )
    assert res.status_code == 200, res.text
    return res.json()["token"]


def test_telegram_status_endpoint(user_token):
    response = client.get(
        "/api/v1/telegram/status",
        headers={"X-User-Token": user_token},
    )
    assert response.status_code == 200
    data = response.json()
    assert "linked" in data
    assert "otp_code" in data or data["linked"] is True


def test_telegram_generate_link_endpoint(user_token):
    response = client.post(
        "/api/v1/telegram/generate-link",
        headers={"X-User-Token": user_token},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "SUCCESS"
    assert "otp_code" in data
    assert data["otp_code"].startswith("CP-")


def test_telegram_bind_endpoint(user_token):
    # First generate link to get valid OTP
    gen_res = client.post(
        "/api/v1/telegram/generate-link",
        headers={"X-User-Token": user_token},
    )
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


def test_telegram_status_rejects_missing_token():
    """RLS: /telegram/status must NOT fall back to user 1 when no token is sent."""
    response = client.get("/api/v1/telegram/status")
    assert response.status_code == 401


def test_telegram_status_ignores_client_user_id_param():
    """RLS: a client-supplied user_id query param must never change whose status is read."""
    response = client.get(
        "/api/v1/telegram/status?user_id=999999",
        headers={"X-User-Token": user_token_for("1")},
    )
    assert response.status_code == 200
    # The route resolves identity purely from the token; user 999999 does not exist
    # and cannot be impersonated, but the request itself stays valid for user 1.
    data = response.json()
    assert "linked" in data


def test_telegram_status_rejects_forged_token():
    """RLS: a tampered/forged token must be rejected with 401, not defaulted."""
    response = client.get(
        "/api/v1/telegram/status",
        headers={"X-User-Token": "forged.token.value"},
    )
    assert response.status_code == 401


def test_issue_token_requires_api_key():
    """Token minting is protected by the shared API key — no key, no token."""
    response = client.post(
        "/api/v1/auth/issue-token",
        json={"user_id": "1", "role": "user"},
    )
    assert response.status_code in (401, 422)


def test_issue_token_roundtrip():
    """Mint a token, verify it works on a protected endpoint."""
    res = client.post(
        "/api/v1/auth/issue-token",
        json={"user_id": "1", "role": "user"},
        headers={"X-API-Key": settings.api_secret_key},
    )
    assert res.status_code == 200
    token = res.json()["token"]
    assert isinstance(token, str) and "." in token

    status = client.get(
        "/api/v1/telegram/status",
        headers={"X-User-Token": token},
    )
    assert status.status_code == 200


def user_token_for(user_id: str) -> str:
    res = client.post(
        "/api/v1/auth/issue-token",
        json={"user_id": user_id, "role": "user"},
        headers={"X-API-Key": settings.api_secret_key},
    )
    assert res.status_code == 200, res.text
    return res.json()["token"]

"""Tests for the Row-Level Security (RLS) layer.

Covers token minting/verification, tamper detection, row scoping, admin
bypass, and the FastAPI dependency wiring.
"""

import sqlite3

import pytest
from fastapi.testclient import TestClient

from crypto_pulse.api.server import app
from crypto_pulse.config.settings import settings
from crypto_pulse.db import rls
from crypto_pulse.db.rls import (
    RLSError,
    assert_can_access,
    auth_from_token,
    get_current_user,
    issue_user_token,
    scoped_execute,
    scoped_insert,
    scoped_select,
    set_current_user,
    verify_user_token,
)

client = TestClient(app)


def _memory_db():
    conn = sqlite3.connect(":memory:")
    conn.execute(
        "CREATE TABLE trade_logs (id INTEGER PRIMARY KEY, user_id TEXT, strategy TEXT, pnl REAL)"
    )
    conn.execute(
        "CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, otp_code TEXT, telegram_chat_id TEXT)"
    )
    return conn


def _seed(conn):
    rows = [
        (1, "alice", "strat-a", 10.5),
        (2, "bob", "strat-b", -3.2),
        (3, "alice", "strat-c", 2.0),
    ]
    conn.executemany(
        "INSERT INTO trade_logs (id, user_id, strategy, pnl) VALUES (?, ?, ?, ?)", rows
    )
    conn.execute("INSERT INTO users (id, name) VALUES (1, 'alice'), (2, 'bob')")
    conn.commit()


# ── Token lifecycle ─────────────────────────────────────────────────────────

def test_issue_and_verify_token_roundtrip():
    token = issue_user_token("42")
    user_id, role = verify_user_token(token)
    assert user_id == "42"
    assert role == "user"


def test_token_tamper_detected():
    token = issue_user_token("42")
    tampered = token[:-2] + "xx"
    with pytest.raises(RLSError):
        verify_user_token(tampered)


def test_token_encodes_user_id_so_it_cannot_be_swapped():
    """Changing the user in a forged token must fail signature verification."""
    forged = issue_user_token("attacker")
    user_id, _ = verify_user_token(forged)
    assert user_id == "attacker"
    # Now try swapping the payload to a different user while keeping the sig.
    import base64
    import json
    body, sig = forged.rsplit(".", 1)
    payload = json.loads(base64.urlsafe_b64decode(body.encode()).decode())
    payload["sub"] = "victim"
    swapped = base64.urlsafe_b64encode(
        json.dumps(payload, sort_keys=True).encode()
    ).decode()
    with pytest.raises(RLSError):
        verify_user_token(f"{swapped}.{sig}")


def test_expired_token_rejected():
    token = issue_user_token("42", ttl_seconds=-1)
    with pytest.raises(RLSError):
        verify_user_token(token)


# ── Row scoping ─────────────────────────────────────────────────────────────

def test_scoped_select_filters_by_current_user():
    conn = _memory_db()
    _seed(conn)
    set_current_user("alice")
    rows = scoped_select(conn, "trade_logs", "id, strategy").fetchall()
    assert {r[1] for r in rows} == {"strat-a", "strat-c"}


def test_scoped_select_respects_where_clause():
    conn = _memory_db()
    _seed(conn)
    set_current_user("alice")
    rows = scoped_select(
        conn, "trade_logs", "id", where="pnl > 0", params=(), order_by="id"
    ).fetchall()
    assert [r[0] for r in rows] == [1, 3]


def test_scoped_insert_assigns_owner():
    conn = _memory_db()
    _seed(conn)
    set_current_user("bob")
    scoped_insert(conn, "trade_logs", {"id": 4, "strategy": "strat-d", "pnl": 7.0})
    rows = scoped_select(conn, "trade_logs", "strategy").fetchall()
    assert {r[0] for r in rows} == {"strat-b", "strat-d"}


def test_anonymous_insert_rejected():
    conn = _memory_db()
    _seed(conn)
    set_current_user(None)
    with pytest.raises(RLSError):
        scoped_insert(conn, "trade_logs", {"id": 5, "strategy": "x", "pnl": 0})


def test_assert_can_access_blocks_cross_user():
    set_current_user("alice")
    assert_can_access("trade_logs", "alice")
    with pytest.raises(RLSError):
        assert_can_access("trade_logs", "bob")


def test_admin_bypasses_row_scoping():
    conn = _memory_db()
    _seed(conn)
    set_current_user("admin", role="admin")
    rows = scoped_select(conn, "trade_logs", "id").fetchall()
    assert len(rows) == 3


# ── scoped_execute raw SQL ──────────────────────────────────────────────────

def test_scoped_execute_select_injects_owner():
    conn = _memory_db()
    _seed(conn)
    set_current_user("alice")
    rows = scoped_execute(conn, "SELECT id, strategy FROM trade_logs").fetchall()
    assert {r[1] for r in rows} == {"strat-a", "strat-c"}


def test_scoped_execute_select_with_existing_where():
    conn = _memory_db()
    _seed(conn)
    set_current_user("alice")
    rows = scoped_execute(
        conn, "SELECT id FROM trade_logs WHERE pnl > 0"
    ).fetchall()
    assert {r[0] for r in rows} == {1, 3}


def test_scoped_execute_delete_injects_owner():
    conn = _memory_db()
    _seed(conn)
    set_current_user("bob")
    scoped_execute(conn, "DELETE FROM trade_logs WHERE id = 2")
    rows = scoped_select(conn, "trade_logs", "id").fetchall()
    assert len(rows) == 0


def test_scoped_execute_update_injects_owner():
    conn = _memory_db()
    _seed(conn)
    set_current_user("alice")
    scoped_execute(
        conn, "UPDATE trade_logs SET pnl = 99 WHERE id = 1"
    )
    rows = scoped_select(conn, "trade_logs", "pnl", order_by="id").fetchall()
    assert [r[0] for r in rows] == [99.0, 2.0]


def test_scoped_execute_raw_insert_blocked():
    conn = _memory_db()
    _seed(conn)
    set_current_user("alice")
    with pytest.raises(RLSError):
        scoped_execute(
            conn, "INSERT INTO trade_logs (id, strategy, pnl) VALUES (9, 'x', 0)"
        )


# ── FastAPI dependency wiring ───────────────────────────────────────────────

def test_auth_from_token_sets_context():
    token = issue_user_token("42")
    result = auth_from_token(token)
    assert result["user_id"] == "42"
    assert get_current_user() == "42"


def test_auth_from_token_missing_rejected():
    with pytest.raises(RLSError):
        auth_from_token(None)


# ── API-level RLS ───────────────────────────────────────────────────────────

def test_issue_token_endpoint_mints_for_configured_user():
    res = client.post(
        "/api/v1/auth/issue-token",
        json={},
        headers={"X-API-Key": settings.api_secret_key},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["user_id"] == settings.app_user_id
    assert body["role"] == "user"
    verify_user_token(body["token"])


def test_issue_token_rejects_arbitrary_user_id():
    res = client.post(
        "/api/v1/auth/issue-token",
        json={"user_id": "alice"},
        headers={"X-API-Key": settings.api_secret_key},
    )
    assert res.status_code == 403


def test_issue_token_cannot_self_escalate_to_admin():
    """A client minting with the shared API key cannot self-escalate to admin."""
    res = client.post(
        "/api/v1/auth/issue-token",
        json={"user_id": settings.app_user_id, "role": "admin"},
        headers={"X-API-Key": settings.api_secret_key},
    )
    # ``role`` is no longer part of the request contract; the server derives it
    # from ADMIN_USER_IDS only.
    assert res.status_code == 200
    user_id, role = verify_user_token(res.json()["token"])
    assert user_id == settings.app_user_id
    assert role == "user"

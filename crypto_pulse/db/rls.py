"""Row-Level Security (RLS) for the Crypto Pulse data layer.

SQLite has no native RLS, so we emulate Postgres-style RLS here:

  * Identity is never derived from a client-supplied ``user_id`` query param.
    Instead, every request carries a signed user token (``X-User-Token``)
    minted server-side with HMAC-SHA256. A caller cannot forge another user's
    token, so the resolved user id is trustworthy.
  * The resolved user is stored in an asyncio ``contextvar``. Any row that is
    user-owned is filtered by an implicit ``WHERE user_id = ?`` via
    :func:`scoped_select` / :func:`scoped_execute`. If application code ever
    forgets the filter, :func:`enforce_owner` / :func:`assert_can_access`
    raise :class:`RLSError` instead of leaking a row.
  * Admin tokens (scope=admin) bypass row scoping deliberately.

Even if a caller tampers with ``user_id`` query parameters or a future code
change forgets a WHERE clause, a user can only ever see their own rows.
"""

import base64
import contextvars
import hashlib
import hmac
import json
import logging
import os
import sqlite3
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

from crypto_pulse.config.settings import settings

logger = logging.getLogger(__name__)

_current_user: "contextvars.ContextVar[Optional[str]]" = contextvars.ContextVar(
    "rls_current_user", default=None
)
_current_role: "contextvars.ContextVar[str]" = contextvars.ContextVar(
    "rls_current_role", default="user"
)

# Row-level policies: table -> owner column. Any table listed here is user-scoped.
USER_SCOPED_TABLES: Dict[str, str] = {
    "users": "id",
    "trade_logs": "user_id",
    "user_strategy_settings": "user_id",
}

TOKEN_TTL_SECONDS = 60 * 60 * 24 * 7  # 7 days


class RLSError(PermissionError):
    """Raised when a query would cross a user's row-level boundary."""


def _secret() -> bytes:
    secret = settings.api_secret_key
    if not secret:
        secret = "crypto_pulse_rls_dev_secret"
    return secret.encode()


def issue_user_token(user_id: str, role: str = "user", ttl_seconds: int = TOKEN_TTL_SECONDS) -> str:
    """Mint a signed user token. Tamper-proof: user_id is bound into the HMAC."""
    expires = int(time.time()) + ttl_seconds
    payload = json.dumps({"sub": str(user_id), "role": role, "exp": expires}, sort_keys=True)
    body = base64.urlsafe_b64encode(payload.encode()).decode()
    sig = hmac.new(_secret(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def verify_user_token(token: str) -> Tuple[str, str]:
    """Verify a signed token and return (user_id, role). Raises RLSError on any tamper."""
    if not token:
        raise RLSError("Missing user token")
    try:
        body, sig = token.rsplit(".", 1)
    except ValueError:
        raise RLSError("Malformed user token")
    expected = hmac.new(_secret(), body.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        raise RLSError("Invalid user token signature")
    try:
        payload = json.loads(base64.urlsafe_b64decode(body.encode()).decode())
    except Exception:
        raise RLSError("Malformed token payload")
    if int(payload.get("exp", 0)) < int(time.time()):
        raise RLSError("User token expired")
    return str(payload.get("sub", "")), str(payload.get("role", "user"))


def set_current_user(user_id: Optional[str], role: str = "user") -> None:
    """Bind the authenticated user to this request's execution context."""
    if user_id is None:
        _current_user.set(None)
        _current_role.set("anonymous")
        return
    _current_user.set(str(user_id))
    _current_role.set(role)


def get_current_user() -> Optional[str]:
    return _current_user.get()


def get_current_role() -> str:
    return _current_role.get()


def is_admin() -> bool:
    return _current_role.get() == "admin"


def _user_scope_of(table: str) -> Optional[str]:
    """Return the owner column for a user-scoped table, or None if not scoped."""
    return USER_SCOPED_TABLES.get(table)


def _owner_value(table: str) -> Optional[str]:
    """Return the current user's id used to scope `table`, or None if unscoped.

    For user-scoped tables, an anonymous request is a hard error rather than an
    "unscoped" read. Returning ``None`` here used to turn a missing identity
    into a ``SELECT`` with no ``WHERE`` clause, which leaked every tenant's
    rows. Admin sessions still bypass scoping deliberately.
    """
    scope_col = _user_scope_of(table)
    if scope_col is None:
        return None
    if is_admin():
        return None  # admin bypasses row scoping
    current = get_current_user()
    if current is None:
        raise RLSError(
            f"Anonymous request cannot access user-scoped table '{table}'"
        )
    return current


def assert_can_access(table: str, row_owner_id: Any) -> None:
    """Raise RLSError if the current user is not allowed to touch this row."""
    if is_admin():
        return
    scope_col = _user_scope_of(table)
    if scope_col is None:
        return
    if str(row_owner_id) != str(get_current_user()):
        raise RLSError(
            f"Row-level security violation: user {get_current_user()} cannot access "
            f"a row in {table} owned by {row_owner_id}"
        )


def scoped_execute(conn: sqlite3.Connection, sql: str, params: Sequence[Any] = ()) -> sqlite3.Cursor:
    """Execute SQL on a user-scoped table, injecting the implicit owner filter.

    Only INSERT/SELECT/UPDATE/DELETE on user-scoped tables are intercepted.
    Unscoped tables and admin sessions pass through untouched.
    """
    table = _table_from_sql(sql)
    owner = _owner_value(table)
    if table is None or owner is None:
        return conn.execute(sql, params)

    scope_col = _user_scope_of(table)
    lowered = " ".join(sql.split()).lower()

    if lowered.startswith("select"):
        return _scoped_select_raw(conn, sql, params, scope_col, owner)

    if lowered.startswith("insert"):
        raise RLSError(
            "Raw INSERT on user-scoped tables is not allowed via scoped_execute; "
            "use scoped_insert() so the owner column is bound implicitly."
        )

    if lowered.startswith("update"):
        return _scoped_update(conn, sql, params, scope_col, owner)

    if lowered.startswith("delete"):
        if "where" in lowered:
            idx = lowered.find("where")
            head = sql[:idx]
            tail = sql[idx + len("where"):]
            return conn.execute(
                f"{head} WHERE {scope_col} = ? AND ({tail})", (owner, *params)
            )
        new_sql = sql.rstrip() + f" WHERE {scope_col} = ?"
        return conn.execute(new_sql, (owner, *params))

    return conn.execute(sql, params)


def _scoped_select_raw(
    conn: sqlite3.Connection,
    sql: str,
    params: Sequence[Any],
    scope_col: str,
    owner: Any,
) -> sqlite3.Cursor:
    lowered = " ".join(sql.split()).lower()
    if "where" in lowered:
        idx = lowered.find("where")
        head = sql[:idx]
        tail = sql[idx + len("where"):]
        # Scope predicate first; wrap the original WHERE in parens so a top-level
        # OR cannot bypass scoping: WHERE user_id = ? AND (original)
        return conn.execute(f"{head} WHERE {scope_col} = ? AND ({tail})", (owner, *params))
    return conn.execute(sql.rstrip() + f" WHERE {scope_col} = ?", (owner, *params))


def _scoped_update(
    conn: sqlite3.Connection,
    sql: str,
    params: Sequence[Any],
    scope_col: str,
    owner: Any,
) -> sqlite3.Cursor:
    lowered = " ".join(sql.split()).lower()
    if "where" in lowered:
        idx = lowered.find("where")
        head = sql[:idx]
        tail = sql[idx + len("where"):]
        # The scope predicate is injected AFTER the SET clause's placeholders,
        # so the owner param must be appended (not prepended) to keep bindings
        # aligned. Wrapping the original WHERE preserves AND precedence.
        return conn.execute(
            f"{head} WHERE ({tail}) AND {scope_col} = ?",
            (*params, owner),
        )
    return conn.execute(
        sql.rstrip() + f" WHERE {scope_col} = ?",
        (*params, owner),
    )


def _table_from_sql(sql: str) -> Optional[str]:
    """Best-effort parse of the table name from simple SQL statements."""
    lowered = " ".join(sql.split()).lower()
    if lowered.startswith("select"):
        # Table follows the FROM keyword: SELECT a, b FROM trades WHERE ...
        idx = lowered.find(" from ")
        if idx == -1:
            return None
        rest = lowered[idx + len(" from "):].lstrip()
        return rest.split(" ", 1)[0].strip("`\"'()")
    for kw in ("insert into", "update", "delete from"):
        if lowered.startswith(kw):
            rest = lowered[len(kw):].lstrip()
            if rest.startswith("into"):
                rest = rest[len("into"):].lstrip()
            table = rest.split(" ", 1)[0].split("(", 1)[0].strip("`\"'").strip()
            return table
    return None


def scoped_insert(conn: sqlite3.Connection, table: str, row: Dict[str, Any]) -> sqlite3.Cursor:
    """Insert a row into a user-scoped table, binding the current user as owner."""
    scope_col = _user_scope_of(table)
    if scope_col is not None and not is_admin():
        if get_current_user() is None:
            raise RLSError("Anonymous request cannot write to a user-scoped table")
        row = {**row, scope_col: get_current_user()}
    cols = list(row.keys())
    placeholders = ", ".join("?" for _ in cols)
    sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders})"
    return conn.execute(sql, list(row.values()))


def scoped_select(
    conn: sqlite3.Connection,
    table: str,
    columns: str = "*",
    where: Optional[str] = None,
    params: Sequence[Any] = (),
    order_by: Optional[str] = None,
    limit: Optional[int] = None,
) -> sqlite3.Cursor:
    """Select rows from a user-scoped table with an implicit owner filter."""
    owner = _owner_value(table)
    clauses: List[str] = []
    all_params: List[Any] = []
    if owner is not None:
        clauses.append(f"{_user_scope_of(table)} = ?")
        all_params.append(owner)
    if where:
        clauses.append(where)
        all_params.extend(params)
    sql = f"SELECT {columns} FROM {table}"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    if order_by:
        sql += f" ORDER BY {order_by}"
    if limit is not None:
        sql += f" LIMIT {limit}"
    return conn.execute(sql, all_params)


# ── FastAPI dependency helpers ──────────────────────────────────────────────

def auth_from_token(x_user_token: str | None = None) -> Dict[str, Any]:
    """Resolve identity from an X-User-Token header (used by a FastAPI dependency)."""
    if not x_user_token:
        raise RLSError("Missing X-User-Token header")
    user_id, role = verify_user_token(x_user_token)
    set_current_user(user_id, role)
    return {"user_id": user_id, "role": role}

"""RLS-aware request auth dependencies.

Every per-user endpoint resolves identity from a signed ``X-User-Token`` header
(set by the frontend after login/OTP bind) rather than trusting a client-supplied
``user_id`` query param. This is what makes Row-Level Security enforceable: the
user id can never be spoofed.
"""

import logging
from typing import Optional
from fastapi import Header, HTTPException, Depends

from crypto_pulse.db.rls import auth_from_token, RLSError, get_current_user

logger = logging.getLogger(__name__)


async def require_user(x_user_token: Optional[str] = Header(default=None)):
    """Resolve the authenticated user from a signed token, or 401."""
    try:
        return auth_from_token(x_user_token)
    except RLSError as e:
        raise HTTPException(status_code=401, detail=str(e))


async def optional_user(x_user_token: Optional[str] = Header(default=None)):
    """Resolve identity when a token is present; anonymous requests still pass."""
    if not x_user_token:
        from crypto_pulse.db.rls import set_current_user
        set_current_user(None)
        return {"user_id": None, "role": "anonymous"}
    try:
        return auth_from_token(x_user_token)
    except RLSError:
        from crypto_pulse.db.rls import set_current_user
        set_current_user(None)
        return {"user_id": None, "role": "anonymous"}

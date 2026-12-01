"""Shared auth dependency for sensitive endpoints.

Two accepted credential types:

* ``X-API-Key`` — a server-to-server shared secret (nginx injects it only on
  the token-minting endpoint). Never exposed to browsers.
* ``X-User-Token`` — the HMAC-signed, short-lived identity token the frontend
  obtains from ``/auth/issue-token`` and sends on every request.

Auth fails closed: if no API key is configured and no valid user token is
presented, protected routes return 503/401 instead of silently allowing access.
"""

import hmac
import logging
from typing import Optional

from fastapi import Header, HTTPException

from crypto_pulse.config.settings import settings
from crypto_pulse.db.rls import RLSError, auth_from_token

logger = logging.getLogger(__name__)


async def require_api_key(
    x_api_key: Optional[str] = Header(default=None),
    x_user_token: Optional[str] = Header(default=None),
) -> None:
    """Authorize a request with the server API key or a signed user token."""
    # 1) Server-to-server shared key (constant-time comparison).
    if x_api_key and settings.api_secret_key:
        if hmac.compare_digest(x_api_key, settings.api_secret_key):
            return

    # 2) Browser path: a signed user token, which also binds the RLS identity.
    if x_user_token:
        try:
            auth_from_token(x_user_token)
            return
        except RLSError:
            logger.warning("Rejected request with invalid X-User-Token")

    # 3) Fail closed. An unconfigured key is a deployment error, not an
    #    invitation to disable auth.
    if not settings.api_secret_key:
        raise HTTPException(
            status_code=503,
            detail="API authentication is not configured (API_SECRET_KEY missing)",
        )
    raise HTTPException(status_code=401, detail="Invalid or missing credentials")

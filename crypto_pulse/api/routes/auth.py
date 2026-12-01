"""Auth endpoints: mint the signed X-User-Token that RLS depends on.

Identity for per-user endpoints comes from a signed token minted here. Only the
shared API key (injected by nginx from ``API_SECRET_KEY``) can call this
endpoint, so a browser cannot mint tokens directly.

Two hard rules keep this from becoming a privilege-escalation primitive:

* The caller may not choose an arbitrary ``user_id``. Tokens are minted for
  ``settings.app_user_id`` only (the demo app is single-user). Deployments with
  a real login flow should replace this endpoint with an authenticator.
* The caller may never request ``role=admin``. ``role=admin`` is granted only
  when the resolved user id is listed in ``settings.admin_user_ids``, which is
  operator-controlled configuration — never request data.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from crypto_pulse.api.middleware.auth import require_api_key
from crypto_pulse.config.settings import settings
from crypto_pulse.db.rls import issue_user_token

logger = logging.getLogger(__name__)
router = APIRouter(tags=["auth"])


class TokenRequest(BaseModel):
    # Retained for compatibility but never trusted: the server decides identity.
    user_id: str | None = None


def _admin_ids() -> set[str]:
    return {
        item.strip()
        for item in (settings.admin_user_ids or "").split(",")
        if item.strip()
    }


@router.post("/auth/issue-token")
async def issue_token(body: TokenRequest | None = None, _: None = Depends(require_api_key)):
    """Mint a signed user token for the configured application user.

    Protected by the shared API key (nginx injects ``X-API-Key`` from
    ``API_SECRET_KEY``), so only the trusted frontend can mint tokens. The
    returned token is opaque and tamper-proof; clients send it back as the
    ``X-User-Token`` header on per-user endpoints.
    """
    app_user_id = str(settings.app_user_id or "").strip()
    if not app_user_id:
        raise HTTPException(
            status_code=503, detail="APP_USER_ID is not configured; refusing to mint tokens"
        )

    requested = (body.user_id if body else None) or app_user_id
    requested = str(requested).strip()
    if requested != app_user_id:
        raise HTTPException(
            status_code=403,
            detail="This deployment can only mint a token for its configured application user",
        )

    role = "admin" if app_user_id in _admin_ids() else "user"
    token = issue_user_token(app_user_id, role=role)
    return {"status": "SUCCESS", "user_id": app_user_id, "role": role, "token": token}

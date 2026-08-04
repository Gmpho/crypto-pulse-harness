"""Auth endpoints: mint the signed X-User-Token that RLS depends on.

Identity for per-user endpoints comes from a signed token minted here. Only the
shared API key (injected by nginx from ``API_SECRET_KEY``) can mint tokens, so a
user can never forge another user's id.
"""

import logging
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel

from crypto_pulse.api.middleware.auth import require_api_key
from crypto_pulse.db.rls import issue_user_token, RLSError

logger = logging.getLogger(__name__)
router = APIRouter(tags=["auth"])


class TokenRequest(BaseModel):
    user_id: str = "1"
    role: str = "user"


@router.post("/auth/issue-token")
async def issue_token(body: TokenRequest, _: None = Depends(require_api_key)):
    """Mint a signed user token for the given user id.

    Protected by the shared API key (nginx injects ``X-API-Key`` from
    ``API_SECRET_KEY``), so only the trusted frontend can mint tokens. The
    returned token is opaque and tamper-proof; clients send it back as the
    ``X-User-Token`` header on per-user endpoints.
    """
    if not body.user_id or not str(body.user_id).strip():
        raise HTTPException(status_code=400, detail="user_id is required")
    if body.role not in ("user", "admin"):
        raise HTTPException(status_code=400, detail="role must be 'user' or 'admin'")
    token = issue_user_token(str(body.user_id), role=body.role)
    return {"status": "SUCCESS", "user_id": str(body.user_id), "role": body.role, "token": token}

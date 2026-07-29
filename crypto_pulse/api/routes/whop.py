"""Whop integration — webhooks, membership verification, and plans."""

import logging
import base64
import json
from fastapi import APIRouter, Request, Response, BackgroundTasks, Query
from standardwebhooks import Webhook as WebhookVerifier, WebhookVerificationError
from crypto_pulse.config.settings import settings

logger = logging.getLogger(__name__)
router = APIRouter(tags=["whop"])

_memberships: dict[str, dict] = {}


def _get_verifier() -> WebhookVerifier | None:
    secret = settings.whop_webhook_secret
    if not secret:
        return None
    b64 = base64.b64encode(secret.encode()).decode()
    return WebhookVerifier(b64)


@router.post("/api/v1/webhooks/whop")
async def whop_webhook(request: Request, background: BackgroundTasks):
    verifier = _get_verifier()
    body = await request.body()
    headers = dict(request.headers)

    if verifier:
        try:
            event = verifier.verify(body, headers)
        except WebhookVerificationError as e:
            logger.warning(f"Whop webhook verification failed: {e}")
            return Response(status_code=401)
    else:
        logger.warning("WHOP_WEBHOOK_SECRET not set — skipping verification")
        event = json.loads(body)

    event_type = event.get("type", "")
    data = event.get("data", {})

    if event_type == "membership.activated":
        user_id = data.get("user", {}).get("id")
        plan_id = data.get("plan", {}).get("id")
        _memberships[user_id] = {
            "status": "active",
            "plan_id": plan_id,
            "membership_id": data.get("id"),
            "tier": "pro" if plan_id and "pro" in str(plan_id).lower() else "starter",
        }
        logger.info(f"Membership activated: user={user_id} plan={plan_id}")

    elif event_type == "membership.deactivated":
        user_id = data.get("user", {}).get("id")
        _memberships.pop(user_id, None)
        logger.info(f"Membership deactivated: user={user_id}")

    elif event_type == "payment.succeeded":
        logger.info(f"Payment succeeded: {data.get('id')}")

    return Response(status_code=200)


@router.get("/api/v1/whop/membership/me")
async def get_my_membership(user_id: str = Query(default="", description="User ID from Whop")):
    if not user_id:
        return {"status": "inactive", "tier": None}
    membership = _memberships.get(user_id)
    if not membership:
        return {"status": "inactive", "tier": None}
    return {"status": "active", "tier": membership["tier"]}


@router.get("/api/v1/whop/membership/{user_id}")
async def get_membership(user_id: str):
    membership = _memberships.get(user_id)
    if not membership:
        return {"status": "inactive", "tier": None}
    return {"status": "active", "tier": membership["tier"]}


@router.get("/api/v1/whop/plans")
async def list_whop_plans():
    return {
        "plans": [
            {
                "id": "starter",
                "name": "Starter",
                "price": 19,
                "interval": "month",
                "url": "https://whop.com/checkout/plan_Uins91MUqJUPu",
            },
            {
                "id": "pro",
                "name": "Pro",
                "price": 49,
                "interval": "month",
                "url": "https://whop.com/checkout/plan_XagNioNG78uaJ",
            },
        ]
    }
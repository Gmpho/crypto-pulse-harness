"""Execution history and audit log endpoints."""

import logging
from fastapi import APIRouter, Query
from crypto_pulse.devops.telemetry import AuditLogger

logger = logging.getLogger(__name__)
router = APIRouter(tags=["execution"])


@router.get("/executions")
async def get_executions(limit: int = Query(default=20, ge=1, le=200)):
    audit = AuditLogger()
    return {"executions": audit.get_recent_history(limit=limit), "count": min(limit, len(audit.events))}


@router.get("/executions/latest")
async def get_latest_execution():
    audit = AuditLogger()
    history = audit.get_recent_history(limit=1)
    if not history:
        return {"execution": None, "message": "No executions recorded yet"}
    return {"execution": history[0]}


@router.get("/executions/status")
async def get_execution_summary():
    audit = AuditLogger()
    total = len(audit.events)
    loop_starts = sum(1 for e in audit.events if e.get("event_type") == "START_LOOP")
    loop_ends = sum(1 for e in audit.events if e.get("event_type") == "END_LOOP")
    errors = sum(1 for e in audit.events if "error" in str(e.get("details", "")).lower()
                 or "fail" in str(e.get("details", "")).lower())
    return {
        "total_events": total,
        "loop_starts": loop_starts,
        "loop_ends": loop_ends,
        "errors": errors,
        "healthy": errors == 0,
    }

"""Compliance Audit Logging Engine for CryptoPulse AI.

Generates immutable audit records and compliance documentation for all AI trade decisions,
risk verifications, and agent execution receipts.
"""

import json
import logging
import time
from typing import Dict, Any, List
from pathlib import Path

logger = logging.getLogger(__name__)


class ComplianceAuditLogger:
    """Logs immutable audit trails for security and regulatory compliance."""

    def __init__(self, log_dir: str = "logs"):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.audit_file = self.log_dir / "compliance_audit.jsonl"

    def record_audit_entry(
        self,
        event_type: str,
        user_id: str,
        symbol: str,
        action: str,
        details: Dict[str, Any],
        model_used: str = "none",
        risk_score: float = 0.0,
    ) -> Dict[str, Any]:
        """Creates an immutable compliance audit record."""
        entry = {
            "audit_id": f"audit_{int(time.time() * 1000)}",
            "timestamp_iso": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "event_type": event_type,
            "user_id": user_id,
            "symbol": symbol,
            "action": action,
            "model_used": model_used,
            "risk_score": risk_score,
            "details": details,
        }

        try:
            with open(self.audit_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
            logger.info(f"[AuditLogger] Logged {event_type} for {symbol} ({entry['audit_id']})")
        except Exception as e:
            logger.error(f"[AuditLogger] Failed to write audit record: {e}")

        return entry

    def generate_compliance_report(self, entries: List[Dict[str, Any]]) -> str:
        """Generates a Markdown compliance audit report."""
        report = ["# Compliance & Security Audit Report", ""]
        report.append(f"Generated: {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}")
        report.append(f"Total Events Screened: {len(entries)}")
        report.append("")
        report.append("| Event ID | Type | User ID | Asset | Action | Risk Score | Status |")
        report.append("| :--- | :--- | :--- | :--- | :--- | :--- | :--- |")

        for item in entries:
            event_id = item.get("audit_id", "N/A")
            event_type = item.get("event_type", "UNKNOWN")
            uid = item.get("user_id", "anonymous")
            symbol = item.get("symbol", "N/A")
            action = item.get("action", "N/A")
            risk = item.get("risk_score", 0.0)
            status = "PASSED" if risk < 0.70 else "FLAGGED"
            report.append(f"| `{event_id}` | {event_type} | `{uid}` | {symbol} | {action} | {risk:.2f} | {status} |")

        return "\n".join(report)

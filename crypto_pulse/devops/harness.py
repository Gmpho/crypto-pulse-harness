import time
import logging
from typing import List, Dict, Any
from pydantic import BaseModel, Field


class LoopHarness(BaseModel):
    """DevOps tracking harness for agentic swarm execution loops."""

    user_id: str = Field(default="default_trader", description="Trader identifier for multi-tenant isolation")
    step_count: int = Field(default=0, description="Current loop iteration count")
    max_steps: int = Field(default=5, description="Hard cap on loop iterations")
    total_tokens_used: int = Field(default=0, description="Total token consumption")
    max_token_budget: int = Field(
        default=50000, description="Maximum allowable token budget"
    )
    cost_accumulator_usd: float = Field(
        default=0.0, description="Accumulated API infrastructure costs"
    )
    max_cost_budget_usd: float = Field(
        default=5.0, description="Max allowable infrastructure spend per run"
    )
    max_drawdown_pct: float = Field(
        default=0.05, description="Max allowable drawdown limit (5%)"
    )
    is_kill_switched: bool = Field(
        default=False, description="Manual or automatic kill-switch flag"
    )
    halt_reason: str = Field(default="", description="Reason for execution halt")
    telemetry_events: List[Dict[str, Any]] = Field(
        default_factory=list, description="Telemetry event audit log"
    )

    def log_telemetry_event(self, event_type: str, details: Dict[str, Any]) -> None:
        """Logs a telemetry event into audit log."""
        self.telemetry_events.append({
            "timestamp": time.time(),
            "user_id": self.user_id,
            "event_type": event_type,
            "details": details,
        })

    def increment_step(self, tokens_used: int = 500, cost_usd: float = 0.01) -> bool:
        """Increments step count and updates metrics. Returns True if safe to continue."""
        self.step_count += 1
        self.total_tokens_used += tokens_used
        self.cost_accumulator_usd += cost_usd

        self.log_telemetry_event("STEP_INCREMENT", {
            "step": self.step_count,
            "tokens_used": tokens_used,
            "cost_usd": cost_usd,
        })

        if self.step_count > self.max_steps:
            self.is_kill_switched = True
            self.halt_reason = (
                f"Step count limit exceeded ({self.step_count}/{self.max_steps})"
            )
            logging.warning(f"DevOps Kill-Switch Triggered [{self.user_id}]: {self.halt_reason}")
            self.log_telemetry_event("KILL_SWITCH", {"reason": self.halt_reason})
            return False

        if self.total_tokens_used > self.max_token_budget:
            self.is_kill_switched = True
            self.halt_reason = f"Token budget exceeded ({self.total_tokens_used}/{self.max_token_budget})"
            logging.warning(f"DevOps Kill-Switch Triggered [{self.user_id}]: {self.halt_reason}")
            self.log_telemetry_event("KILL_SWITCH", {"reason": self.halt_reason})
            return False

        if self.cost_accumulator_usd > self.max_cost_budget_usd:
            self.is_kill_switched = True
            self.halt_reason = f"Infrastructure cost budget exceeded (${self.cost_accumulator_usd:.4f}/${self.max_cost_budget_usd:.2f})"
            logging.warning(f"DevOps Kill-Switch Triggered [{self.user_id}]: {self.halt_reason}")
            self.log_telemetry_event("KILL_SWITCH", {"reason": self.halt_reason})
            return False

        return True

    def trigger_manual_halt(self, reason: str) -> None:
        """Manually trigger the circuit breaker kill-switch."""
        self.is_kill_switched = True
        self.halt_reason = f"Manual Halt: {reason}"
        logging.error(f"DevOps Manual Kill-Switch [{self.user_id}]: {reason}")
        self.log_telemetry_event("MANUAL_HALT", {"reason": reason})


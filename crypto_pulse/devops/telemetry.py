"""Structured Audit Logger & OpenTelemetry Telemetry Profiler."""

import json
import logging
import time
from pathlib import Path
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)


class AuditLogger:
    """Logs all swarm transitions to JSON with optional OpenTelemetry tracing."""

    def __init__(self, log_dir: str = "logs", enable_otel: bool = False):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.log_file = self.log_dir / "audit_telemetry.json"
        self.events: List[Dict[str, Any]] = []
        self.enable_otel = enable_otel
        self._tracer = None

        setup_langsmith_tracing()

        if self.enable_otel:
            self._init_otel()


    def _init_otel(self):
        """Initializes OpenTelemetry tracer provider."""
        try:
            from opentelemetry import trace
            from opentelemetry.sdk.trace import TracerProvider
            from opentelemetry.sdk.trace.export import BatchSpanProcessor
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

            provider = TracerProvider()
            exporter = OTLPSpanExporter()
            provider.add_span_processor(BatchSpanProcessor(exporter))
            trace.set_tracer_provider(provider)
            self._tracer = trace.get_tracer("crypto-pulse-2026")
            logger.info("OpenTelemetry tracing initialized.")
        except ImportError:
            logger.warning("OpenTelemetry packages not installed; skipping.")
            self.enable_otel = False
        except Exception as e:
            logger.warning(f"OpenTelemetry init failed: {e}")
            self.enable_otel = False

    def log_event(
        self,
        event_type: str,
        node_name: str,
        state_data: Dict[str, Any],
        details: str = "",
    ) -> None:
        """Records an event in memory and flushes to JSON file."""
        record = {
            "timestamp": time.time(),
            "datetime": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
            "event_type": event_type,
            "node": node_name,
            "details": details,
            "state_snapshot": state_data,
        }
        self.events.append(record)
        logger.info(f"[TELEMETRY] [{event_type}] node={node_name}: {details}")

        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(record) + "\n")
        except Exception as e:
            logger.error(f"Failed to write audit log: {e}")

        if self.enable_otel and self._tracer:
            with self._tracer.start_as_current_span(f"swarm.{node_name}") as span:
                span.set_attribute("event_type", event_type)
                span.set_attribute("node", node_name)
                span.set_attribute("details", details[:500])

    def log_swarm_span(self, node_name: str, inputs: Dict, outputs: Dict, duration_ms: float):
        """Logs a LangGraph node execution as a span."""
        record = {
            "timestamp": time.time(),
            "event_type": "NODE_EXECUTION",
            "node": node_name,
            "duration_ms": duration_ms,
            "inputs_keys": list(inputs.keys()),
            "output_status": outputs.get("next_node", "UNKNOWN"),
        }
        self.events.append(record)

        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(record) + "\n")
        except Exception as e:
            logger.error(f"Failed to write span log: {e}")

    def get_recent_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        return self.events[-limit:]


def setup_langsmith_tracing():
    """Configures LangSmith environment variables for tracing & monitoring AI agents."""
    import os
    from crypto_pulse.config.settings import settings

    if settings.langchain_tracing_v2 or os.getenv("LANGCHAIN_TRACING_V2") == "true":
        key = settings.langchain_api_key or os.getenv("LANGCHAIN_API_KEY", "")
        if not key:
            logger.info("No LangSmith API key found — tracing disabled.")
            os.environ["LANGCHAIN_TRACING_V2"] = "false"
            return
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ["LANGCHAIN_API_KEY"] = key
        if settings.langchain_project:
            os.environ["LANGCHAIN_PROJECT"] = settings.langchain_project
        if settings.langchain_endpoint:
            os.environ["LANGCHAIN_ENDPOINT"] = settings.langchain_endpoint
        logger.info(f"LangSmith Tracing active for project '{os.environ.get('LANGCHAIN_PROJECT', 'crypto-pulse-2026')}'")


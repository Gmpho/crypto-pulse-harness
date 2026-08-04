"""Per-client-IP sliding-window rate limiting as pure ASGI middleware.

Implemented as a token bucket so the UI's normal polling (several endpoints
every 4–30s) is never throttled, but a runaway loop or hammering client gets a
clean 429 with a `Retry-After` header instead of saturating the API.

Pure ASGI (not BaseHTTPMiddleware) so long-lived streaming responses like the
chat SSE endpoint are not buffered or disturbed.
"""

import logging
import time
from collections import defaultdict

logger = logging.getLogger(__name__)

DEFAULT_PER_MINUTE = 300
DEFAULT_BURST = 20
EXEMPT_PREFIXES = ("/health", "/docs", "/redoc", "/openapi.json")


class RateLimitMiddleware:
    def __init__(
        self,
        app,
        enabled: bool = True,
        per_minute: int = DEFAULT_PER_MINUTE,
        burst: int = DEFAULT_BURST,
    ):
        self.app = app
        self.enabled = enabled
        self.rate = max(1, per_minute) / 60.0  # tokens refilled per second
        self.capacity = max(1, burst)
        self._buckets: dict[str, list] = defaultdict(lambda: [self.capacity, time.monotonic()])
        self._last_cleanup = time.monotonic()

    async def __call__(self, scope, receive, send):
        if not self.enabled or scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        if not path.startswith("/api/") or any(path.startswith(p) for p in EXEMPT_PREFIXES):
            await self.app(scope, receive, send)
            return

        client_ip = self._client_ip(scope)
        retry_after = self._check(client_ip)
        if retry_after is not None:
            await self._send_429(send, retry_after)
            return

        await self.app(scope, receive, send)

    def _client_ip(self, scope) -> str:
        """Best-effort real client IP (nginx sets X-Forwarded-For / X-Real-IP)."""
        headers = {
            (k.decode("latin-1").lower()): v.decode("latin-1")
            for k, v in scope.get("headers", [])
        }
        xff = headers.get("x-forwarded-for", "").split(",")[0].strip()
        if xff:
            return xff
        xreal = headers.get("x-real-ip", "").strip()
        if xreal:
            return xreal
        client = scope.get("client")
        return client[0] if client else "unknown"

    def _check(self, client_ip: str) -> int | None:
        """Token-bucket check. Returns seconds-to-wait if throttled, else None."""
        now = time.monotonic()
        tokens, last = self._buckets[client_ip]

        refill = (now - last) * self.rate
        tokens = min(self.capacity, tokens + refill)
        self._buckets[client_ip] = [tokens, now]

        if tokens >= 1.0:
            self._buckets[client_ip][0] -= 1.0
            self._periodic_cleanup(now)
            return None

        wait = (1.0 - tokens) / self.rate if self.rate else 60
        self._periodic_cleanup(now)
        return max(1, int(wait) + 1)

    def _periodic_cleanup(self, now: float) -> None:
        """Drop idle buckets occasionally to bound memory."""
        if now - self._last_cleanup < 60:
            return
        self._last_cleanup = now
        for ip in list(self._buckets.keys()):
            tokens, last = self._buckets[ip]
            if tokens >= self.capacity and (now - last) > 120:
                del self._buckets[ip]

    @staticmethod
    async def _send_429(send, retry_after: int) -> None:
        body = (
            '{"status":"error","code":429,'
            f'"message":"Rate limit exceeded. Try again in {retry_after}s.",'
            f'"detail":"Too many requests — slow down."}}'
        ).encode()
        headers = [
            (b"content-type", b"application/json"),
            (b"retry-after", str(retry_after).encode()),
            (b"cache-control", b"no-store"),
        ]
        await send({"type": "http.response.start", "status": 429, "headers": headers})
        await send({"type": "http.response.body", "body": body})


def make_rate_limit_middleware(app):
    """Build the middleware from the shared settings (values resolved at startup)."""
    from crypto_pulse.config.settings import settings

    return RateLimitMiddleware(
        app,
        enabled=settings.rate_limit_enabled,
        per_minute=settings.rate_limit_per_minute,
        burst=settings.rate_limit_burst,
    )

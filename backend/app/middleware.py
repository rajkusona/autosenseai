"""Request logging + in-memory sliding-window rate limiting (per client IP)."""
import logging
import time
import uuid
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

log = logging.getLogger("autosense.http")
LLM_PATHS = ("/api/diagnostics/analyze", "/api/chat")


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, general_per_minute: int, llm_per_minute: int, auth_per_minute: int = 10):
        super().__init__(app)
        self.limits = {"general": general_per_minute, "llm": llm_per_minute, "auth": auth_per_minute}
        self.hits: dict[tuple[str, str], deque] = defaultdict(deque)

    async def dispatch(self, request, call_next):
        if request.method == "OPTIONS" or not request.url.path.startswith("/api") or request.url.path == "/api/health":
            return await call_next(request)
        if request.method == "POST" and request.url.path.startswith("/api/auth/"):
            bucket = "auth"  # slows brute-forcing of the one-time code
        else:
            bucket = "llm" if request.method == "POST" and request.url.path.startswith(LLM_PATHS) else "general"
        key = (request.client.host if request.client else "unknown", bucket)
        now, window = time.monotonic(), self.hits[key]
        while window and now - window[0] > 60:
            window.popleft()
        if len(window) >= self.limits[bucket]:
            retry = max(1, int(60 - (now - window[0])))
            log.warning("Rate limit hit: %s %s", key[0], bucket)
            return JSONResponse({"error": "rate_limited", "detail": f"Too many requests. Try again in {retry}s."},
                                status_code=429, headers={"Retry-After": str(retry)})
        window.append(now)
        return await call_next(request)


class RequestLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        rid, start = uuid.uuid4().hex[:8], time.perf_counter()
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        response.headers["X-Content-Type-Options"] = "nosniff"
        log.info("%s %s -> %s (%.0f ms) [%s]", request.method, request.url.path, response.status_code,
                 (time.perf_counter() - start) * 1000, rid)
        return response

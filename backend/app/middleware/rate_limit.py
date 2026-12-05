import time
from collections import defaultdict, deque
from typing import Deque, Dict

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import settings
from app.database.session import get_redis


class RateLimitMiddleware:
    """Pure ASGI sliding-window API rate limiter backed by Redis with in-memory fallback."""

    def __init__(self, app: ASGIApp):
        self.app = app
        self._memory_buckets: Dict[str, Deque[float]] = defaultdict(deque)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        if path in ("/health", "/health/ready", "/docs", "/openapi.json", "/redoc"):
            await self.app(scope, receive, send)
            return

        client = scope.get("client")
        client_ip = client[0] if client else "unknown"
        limit = settings.RATE_LIMIT_PER_MINUTE
        window_seconds = 60

        redis_client = get_redis()
        if redis_client is not None:
            key = f"ratelimit:{client_ip}:{int(time.time() // window_seconds)}"
            try:
                count = redis_client.incr(key)
                if count == 1:
                    redis_client.expire(key, window_seconds)
                if count > limit:
                    resp = JSONResponse({"detail": "Rate limit exceeded"}, status_code=429)
                    await resp(scope, receive, send)
                    return
            except Exception:
                pass
        else:
            now = time.time()
            bucket = self._memory_buckets[client_ip]
            while bucket and now - bucket[0] > window_seconds:
                bucket.popleft()
            if len(bucket) >= limit:
                resp = JSONResponse({"detail": "Rate limit exceeded"}, status_code=429)
                await resp(scope, receive, send)
                return
            bucket.append(now)

        await self.app(scope, receive, send)

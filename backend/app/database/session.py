import os
import time
from typing import Generator, Optional
import redis

from app.core.config import settings
from app.database.connection import SessionLocal


def get_db() -> Generator:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


_redis_client: Optional[redis.Redis] = None
_redis_last_attempt: float = 0.0
_REDIS_RETRY_COOLDOWN_SECONDS = 30.0


def get_redis() -> Optional[redis.Redis]:
    global _redis_client, _redis_last_attempt
    if os.environ.get("DISABLE_REDIS", "").lower() in ("1", "true", "yes"):
        return None
    if _redis_client is not None:
        return _redis_client
    now = time.monotonic()
    if now - _redis_last_attempt < _REDIS_RETRY_COOLDOWN_SECONDS:
        return None
    _redis_last_attempt = now
    try:
        client = redis.Redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=0.3,
            socket_timeout=0.3,
        )
        client.ping()
        _redis_client = client
        return _redis_client
    except Exception:
        return None

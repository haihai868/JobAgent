import os
import threading
import time
from collections import defaultdict, deque
from typing import Callable, Optional
from fastapi import Depends, HTTPException, Request, status

from app.api.deps import get_current_user_optional
from app.core.config import settings
from app.models.user import User


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter keyed by bucket and client identity."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, max_requests: int, window_seconds: int = 60) -> Optional[int]:
        """Record request if within limit, else return Retry-After seconds."""
        if max_requests <= 0:
            return None

        now = time.monotonic()
        cutoff = now - window_seconds

        with self._lock:
            bucket = self._events[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= max_requests:
                retry_after = max(1, int(window_seconds - (now - bucket[0])) + 1)
                return retry_after

            bucket.append(now)
            return None

    def reset(self) -> None:
        """Clear all tracked rate-limit windows (intended for test isolation)."""
        with self._lock:
            self._events.clear()


rate_limiter = SlidingWindowRateLimiter()


def _is_rate_limit_active() -> bool:
    testing_flag = (os.getenv("TESTING") if "TESTING" in os.environ else settings.TESTING).strip()
    return testing_flag != "1" and settings.RATE_LIMIT_ENABLED


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip() or "unknown"
    return request.client.host if request.client else "unknown"


def rate_limit_auth(request: Request) -> None:
    """Apply per-IP sliding-window rate limit to authentication endpoints."""
    if not _is_rate_limit_active():
        return

    key = f"auth:{request.url.path}:{_client_ip(request)}"
    retry_after = rate_limiter.check(key, settings.RATE_LIMIT_AUTH_PER_MINUTE, window_seconds=60)
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication requests. Please try again later.",
            headers={"Retry-After": str(retry_after)},
        )


def rate_limit_chat(
    request: Request,
    current_user: Optional[User] = Depends(get_current_user_optional),
) -> None:
    """Apply per-user or per-IP sliding-window rate limit to chatbot requests."""
    if not _is_rate_limit_active():
        return

    identity = f"user:{current_user.id}" if current_user else f"ip:{_client_ip(request)}"
    key = f"chat:{identity}"
    retry_after = rate_limiter.check(key, settings.RATE_LIMIT_CHAT_PER_MINUTE, window_seconds=60)
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many chat requests. Please wait a moment and try again.",
            headers={"Retry-After": str(retry_after)},
        )

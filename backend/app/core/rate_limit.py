from collections import defaultdict, deque
from threading import Lock
import time

from fastapi import Depends, HTTPException, Request, status

from app.core.config import Settings, get_settings


class InMemoryRateLimiter:
    """Simple sliding-window rate limiter keyed by client IP address."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str, max_requests: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds

        with self._lock:
            timestamps = self._hits[key]
            while timestamps and timestamps[0] <= cutoff:
                timestamps.popleft()

            if len(timestamps) >= max_requests:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please wait a moment and try again.",
                )

            timestamps.append(now)

    def reset(self) -> None:
        """Clear tracked request history (used in unit tests)."""
        with self._lock:
            self._hits.clear()


rate_limiter = InMemoryRateLimiter()


def limit_auth_requests(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    """Protect authentication endpoints from brute-force or automated floods."""
    client_host = request.client.host if request.client else "unknown"
    rate_limiter.check(
        key=f"auth:{client_host}",
        max_requests=settings.auth_rate_limit_requests,
        window_seconds=settings.auth_rate_limit_window_seconds,
    )


def limit_chat_requests(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    """Rate-limit chatbot RAG queries per client IP to protect Gemini API quota."""
    client_host = request.client.host if request.client else "unknown"
    rate_limiter.check(
        key=f"chat:{client_host}",
        max_requests=settings.chat_rate_limit_requests,
        window_seconds=settings.chat_rate_limit_window_seconds,
    )


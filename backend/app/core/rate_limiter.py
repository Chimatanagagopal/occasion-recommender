"""Thread-safe fixed-window rate limiting for recommendation requests."""

from collections import deque
from threading import Lock
from time import monotonic


class RateLimiter:
    """Allow a configured number of requests per client in a rolling minute."""

    def __init__(self, limit: int, window_seconds: int = 60) -> None:
        """Initialize a limiter with a request limit and window duration."""
        self._limit = limit
        self._window_seconds = window_seconds
        self._requests: dict[str, deque[float]] = {}
        self._lock = Lock()

    def allow_request(self, client_id: str) -> bool:
        """Record a request and report whether it is within the configured limit."""
        now = monotonic()
        cutoff = now - self._window_seconds
        with self._lock:
            requests = self._requests.setdefault(client_id, deque())
            while requests and requests[0] <= cutoff:
                requests.popleft()
            if len(requests) >= self._limit:
                return False
            requests.append(now)
            return True

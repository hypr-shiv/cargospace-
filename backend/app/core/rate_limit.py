import time
from collections import defaultdict, deque


class InMemoryRateLimiter:
    """Sliding-window 60s request rate limiter per client key."""

    def __init__(self, max_requests_per_minute: int = 180) -> None:
        self.max_requests = max_requests_per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(
        self, key: str, limit: int | None = None, now: float | None = None
    ) -> tuple[bool, int]:
        cap = limit if limit is not None else self.max_requests
        ts = now if now is not None else time.monotonic()
        cutoff = ts - 60.0
        bucket = self._hits[key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= cap:
            retry_after = max(1, int(round(60.0 - (ts - bucket[0]))))
            return False, retry_after
        bucket.append(ts)
        return True, 0

    def reset(self) -> None:
        self._hits.clear()

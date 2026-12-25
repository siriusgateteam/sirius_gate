import time
from collections import OrderedDict
from threading import Lock


class AccessRateLimiter:
    """Bounded per-source quota, scoped to one API process."""

    def __init__(self, limit: int, window_seconds: int) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self.buckets: OrderedDict[str, tuple[float, int]] = OrderedDict()
        self.lock = Lock()

    def retry_after(self, host: str) -> int | None:
        with self.lock:
            now = time.monotonic()
            while self.buckets:
                oldest = next(iter(self.buckets))
                if self.buckets[oldest][0] > now:
                    break
                self.buckets.popitem(last=False)
            entry = self.buckets.get(host)
            if entry is None:
                if len(self.buckets) >= 4096:
                    return self.window_seconds
                self.buckets[host] = (now + self.window_seconds, 1)
                return None
            expires_at, count = entry
            if count >= self.limit:
                return max(1, int(expires_at - now) + 1)
            self.buckets[host] = (expires_at, count + 1)
            return None

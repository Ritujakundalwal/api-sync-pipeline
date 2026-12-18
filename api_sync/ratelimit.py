"""Token-bucket rate limiter, written by hand (no library).

Idea: a bucket holds up to `capacity` tokens and refills at `rate` tokens/second.
Each request spends one token; if the bucket is empty we sleep until one is available.
Time and sleep are injected so tests run instantly and deterministically.

Complexity: acquire() is O(1) time and O(1) space.
"""
import time


class TokenBucket:
    def __init__(self, rate, capacity, clock=time.monotonic, sleep=time.sleep):
        if rate <= 0 or capacity < 1:
            raise ValueError("rate must be > 0 and capacity >= 1")
        self.rate = rate
        self.capacity = capacity
        self._clock = clock
        self._sleep = sleep
        self._tokens = float(capacity)
        self._last = clock()

    def _refill(self):
        now = self._clock()
        self._tokens = min(self.capacity, self._tokens + (now - self._last) * self.rate)
        self._last = now

    def acquire(self):
        """Block until one token is available, then spend it. Returns seconds waited."""
        self._refill()
        waited = 0.0
        if self._tokens < 1:
            waited = (1 - self._tokens) / self.rate
            self._sleep(waited)
            self._refill()
        self._tokens -= 1
        return waited

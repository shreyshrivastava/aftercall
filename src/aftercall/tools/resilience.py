"""Timeouts, exponential backoff with jitter, and circuit breakers for external calls."""

import random
import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


class TransientError(Exception):
    """Retryable: timeout, 5xx, connection reset."""


class CircuitOpen(Exception):
    pass


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, reset_after_s: float = 30.0,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.failure_threshold, self.reset_after_s, self.clock = failure_threshold, reset_after_s, clock
        self.failures = 0
        self.opened_at: float | None = None

    def call(self, fn: Callable[[], T]) -> T:
        if self.opened_at is not None:
            if self.clock() - self.opened_at < self.reset_after_s:
                raise CircuitOpen()
            self.opened_at = None  # half-open: allow one trial call
        try:
            result = fn()
        except TransientError:
            self.failures += 1
            if self.failures >= self.failure_threshold:
                self.opened_at = self.clock()
            raise
        self.failures = 0
        return result


def retry(fn: Callable[[], T], *, attempts: int = 4, base_s: float = 0.05, cap_s: float = 1.0,
          sleep: Callable[[float], None] = time.sleep, rng: random.Random | None = None) -> T:
    """Only call with idempotent or idempotency-keyed operations. Full jitter backoff."""
    rng = rng or random.Random()
    for i in range(attempts):
        try:
            return fn()
        except TransientError:
            if i == attempts - 1:
                raise
            sleep(rng.uniform(0, min(cap_s, base_s * 2**i)))
    raise AssertionError("unreachable")

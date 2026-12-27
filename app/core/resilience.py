# Resilience: retry with exponential backoff, rate limiter, circuit breaker
import time
import threading
from collections import defaultdict, deque

from .config import MAX_RETRIES, BACKOFF_BASE_S, RATE_LIMIT_RPM, CIRCUIT_THRESHOLD, CIRCUIT_COOLDOWN_S


class RateLimiter:
    """Sliding-window per-agent RPM limiter."""

    def __init__(self, rpm: int = RATE_LIMIT_RPM):
        self.rpm = rpm
        self._calls = defaultdict(deque)
        self._lock = threading.Lock()

    def acquire(self, agent: str):
        with self._lock:
            now = time.time()
            q = self._calls[agent]
            while q and q[0] < now - 60:
                q.popleft()
            if len(q) >= self.rpm:
                sleep_for = 60 - (now - q[0]) + 0.05
            else:
                q.append(now)
                return 0.0
        time.sleep(max(sleep_for, 0.1))
        return self.acquire(agent)


class CircuitBreaker:
    """Per-agent breaker: closed -> open (threshold fails) -> half-open after cooldown."""

    def __init__(self, threshold: int = CIRCUIT_THRESHOLD, cooldown: int = CIRCUIT_COOLDOWN_S):
        self.threshold = threshold
        self.cooldown = cooldown
        self._fails = defaultdict(int)
        self._opened_at = {}
        self._lock = threading.Lock()

    def allow(self, agent: str) -> bool:
        with self._lock:
            opened = self._opened_at.get(agent)
            if opened is None:
                return True
            if time.time() - opened >= self.cooldown:
                # half-open: allow a single probe
                self._opened_at.pop(agent)
                self._fails[agent] = self.threshold - 1
                return True
            return False

    def record_success(self, agent: str):
        with self._lock:
            self._fails[agent] = 0
            self._opened_at.pop(agent, None)

    def record_failure(self, agent: str):
        with self._lock:
            self._fails[agent] += 1
            if self._fails[agent] >= self.threshold:
                self._opened_at[agent] = time.time()


def with_retries(fn, *args, agent: str = "default", rate_limiter: RateLimiter = None,
                 breaker: CircuitBreaker = None, **kwargs):
    """Run fn with rate limiting + retries + breaker. Returns (result, error)."""
    limiter = rate_limiter or RateLimiter()
    brkr = breaker or CircuitBreaker()
    last_err = None
    for attempt in range(MAX_RETRIES):
        if not brkr.allow(agent):
            return None, f"circuit-open:{agent}"
        limiter.acquire(agent)
        try:
            t0 = time.time()
            result = fn(*args, **kwargs)
            brkr.record_success(agent)
            return result, round((time.time() - t0) * 1000)
        except Exception as e:  # noqa: BLE001 - guardrail boundary
            last_err = f"{type(e).__name__}: {e}"
            brkr.record_failure(agent)
            time.sleep(BACKOFF_BASE_S ** attempt)
    return None, last_err

"""
Small read-only client for Kalshi's public market data.

It stays under Kalshi's speed limit no matter how many threads are running, and
if a request fails (429, 5xx, dropped connection) it waits a bit and tries again,
longer each time. If Kalshi says how long to wait, it listens.

It only ever sends GET requests. Nothing in this project can place an order.
"""
from __future__ import annotations

import logging
import random
import threading
import time

import requests

from .config import KALSHI_BASE

log = logging.getLogger(__name__)


# What each call costs in tokens, taken from Kalshi's X-RateLimit-Cost header on 2026-12-29.
# We get 200 tokens a second per internet address, and can save up 600 at most.
COSTS = [("/orderbooks", 10), ("/historical/trades", 10), ("/historical/cutoff", 10), ("/markets/trades", 50),
         ("/candlesticks", 50), ("/historical/markets", 100), ("/markets", 100), ("/events", 100), ("/series", 100)]


def cost_of(path: str) -> int:
    return next((c for k, c in COSTS if k in path), 100)


class RateLimiter:
    """Keeps us to `rate` tokens a second on average, even with several threads."""

    def __init__(self, rate: float):
        self.rate = rate
        self.capacity = max(100.0, rate)
        self.tokens = self.capacity
        self.t = time.monotonic()
        self.lock = threading.Lock()

    def acquire(self, cost: float = 100):
        with self.lock:                     # can go below zero, which just makes the next caller wait longer
            now = time.monotonic()
            self.tokens = min(self.capacity, self.tokens + (now - self.t) * self.rate)
            self.t = now
            self.tokens -= cost
            wait = -self.tokens / self.rate
        if wait > 0:
            time.sleep(wait)

    def slow_down(self, floor: float):
        """We got a 429, so back off a little."""
        with self.lock:
            self.rate = max(floor, self.rate * 0.93)

    def speed_up(self, max_rate: float):
        """That worked, so creep back up."""
        with self.lock:
            self.rate = min(max_rate, self.rate * 1.002)


class NotFound(RuntimeError):
    """Kalshi says it has no such record (404)."""


class HttpClient:
    def __init__(self, base: str, tokens_per_s: float, max_retries: int = 8, timeout: float = 60,
                 wait_out_outages: bool = False):
        self.base = base.rstrip("/")
        self.limiter = RateLimiter(tokens_per_s)
        self.max_rate = tokens_per_s
        self.max_retries = max_retries
        self.wait_out_outages = wait_out_outages     # True: keep waiting if we're offline or the laptop slept
        self.timeout = timeout
        self._local = threading.local()      # each thread gets its own session
        self.stats = {"requests": 0, "retries": 0, "http_429": 0}

    @property
    def session(self) -> requests.Session:
        s = getattr(self._local, "s", None)
        if s is None:
            s = requests.Session()
            s.headers["User-Agent"] = "research-client/0.1 (read-only)"
            self._local.s = s
        return s

    def get(self, path: str, params: dict | None = None, allow_404: bool = False):
        url = path if path.startswith("http") else f"{self.base}{path}"
        attempt = -1
        while attempt < self.max_retries:
            attempt += 1
            self.limiter.acquire(cost_of(url))
            self.stats["requests"] += 1
            try:
                r = self.session.get(url, params=params, timeout=self.timeout)
            except requests.RequestException as e:      # wifi dropped, DNS hiccup, laptop just woke up...
                self._backoff(attempt, f"network error {type(e).__name__}")
                if self.wait_out_outages:
                    attempt = min(attempt, self.max_retries - 1)
                continue
            if r.status_code == 200:
                self.limiter.speed_up(self.max_rate)
                return r.json()
            if r.status_code == 404 and allow_404:
                return None
            if r.status_code == 429:
                self.stats["http_429"] += 1
                self.limiter.slow_down(self.max_rate / 3)
                ra = r.headers.get("Retry-After")
                self._backoff(attempt, "429", float(ra) if ra and ra.replace(".", "").isdigit() else None)
                continue
            if r.status_code >= 500:
                self._backoff(attempt, f"HTTP {r.status_code}")
                continue
            err = NotFound if r.status_code == 404 else RuntimeError
            raise err(f"GET {url} {params} -> HTTP {r.status_code}: {r.text[:300]}")
        raise RuntimeError(f"GET {url} failed after {self.max_retries} retries")

    def _backoff(self, attempt: int, why: str, retry_after: float | None = None):
        self.stats["retries"] += 1
        delay = retry_after if retry_after else min(60.0, 0.5 * 2 ** attempt) * (0.5 + random.random())
        log.warning("retry %d (%s), sleeping %.1fs", attempt + 1, why, delay)
        time.sleep(delay)

    def paginate(self, path: str, params: dict, key: str):
        """Go through every page of results and hand back the items one by one."""
        params = dict(params)
        while True:
            d = self.get(path, params)
            items = d.get(key) or []
            yield from items
            cur = d.get("cursor")
            if not cur or not items:
                return
            params["cursor"] = cur


def kalshi(tokens_per_s: float, wait_out_outages: bool = False) -> HttpClient:
    return HttpClient(KALSHI_BASE, tokens_per_s, wait_out_outages=wait_out_outages)

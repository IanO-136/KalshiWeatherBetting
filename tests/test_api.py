import time

from weather.api import RateLimiter, cost_of


def test_costs():
    assert cost_of("https://x/historical/markets/A/candlesticks") == 50
    assert cost_of("https://x/historical/trades") == 10
    assert cost_of("https://x/markets/trades") == 50
    assert cost_of("https://x/historical/markets") == 100
    assert cost_of("https://x/markets/orderbooks") == 10


def test_limiter_spends_no_more_than_its_rate():
    r = RateLimiter(1000)
    t = time.monotonic()
    for _ in range(15):
        r.acquire(100)                 # 1500 tokens: we start with 1000 saved, so the other 500 take half a second
    assert 0.45 < time.monotonic() - t < 1.0


def _flaky(n_fail, **k):
    import requests
    from weather.api import HttpClient

    class R:
        status_code = 200
        def json(self):
            return {"ok": 1}

    class S:
        calls = 0
        def get(self, *a, **kw):
            S.calls += 1
            if S.calls <= n_fail:
                raise requests.ConnectionError()
            return R()
    c = HttpClient("https://x", 1e6, **k)
    c._local.s = S()
    c._backoff = lambda *a: None
    return c


def test_downloader_survives_a_long_outage_but_default_gives_up():
    import pytest
    assert _flaky(500, wait_out_outages=True).get("/events") == {"ok": 1}
    with pytest.raises(RuntimeError):
        _flaky(500).get("/events")

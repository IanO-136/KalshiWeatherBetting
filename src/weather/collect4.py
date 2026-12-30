"""Minute quotes for the locked period. Safe to stop and restart.
Recent markets live at a different address, where we can grab several per request."""
import json, logging, sys
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from .api import kalshi
from .collect import candles, f
from .config import DATA_DIR
from .store import write_parquet
log = logging.getLogger("collect4"); COL = ["ticker", "ts", "volume", "bid", "ask"]


def live(api, g):
    """Fetch a few markets from the same event in one go."""
    a, b = int(min(m.open_time for m in g).timestamp()), int(max(m.close_time for m in g).timestamp())
    j = api.get("/markets/candlesticks", {"market_tickers": ",".join(m.ticker for m in g), "start_ts": a, "end_ts": b, "period_interval": 1})
    return [dict(ticker=z["market_ticker"], ts=int(c["end_period_ts"]), volume=f(c.get("volume_fp")), bid=f(c["yes_bid"]["close_dollars"]), ask=f(c["yes_ask"]["close_dollars"])) for z in j["markets"] for c in z["candlesticks"]]


def jobs_of(g):
    J = [("h", [m]) for m in g[g.src != "/markets"].itertuples()]
    for _, e in g[g.src == "/markets"].groupby("event_ticker"):
        x = list(e.itertuples()); n = max(1, min(6, int(9900 // ((e.close_time.max() - e.open_time.min()).total_seconds() / 60 + 2)))); J += [("l", x[i:i + n]) for i in range(0, len(x), n)]
    return J


def load():
    d = pd.read_parquet(DATA_DIR / "r3/locked_markets.parquet")
    for c in ("open_time", "close_time"): d[c] = pd.to_datetime(d[c], utc=True, format="ISO8601")
    return d


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=[logging.FileHandler(DATA_DIR / "collect4.log", encoding="utf-8")])
    api = kalshi(192, wait_out_outages=True); d = load(); jobs = list(d.groupby([d.day.dt.strftime("%Y-%m"), "series"]))
    with ThreadPoolExecutor(14) as ex:
        for i, ((mo, s), g) in enumerate(jobs):
            p = DATA_DIR / f"r3/minute_locked/{s}_{mo}.parquet"
            if p.exists(): continue
            rows = [r for x in ex.map(lambda j: candles(api, j[1][0]) if j[0] == "h" else live(api, j[1]), jobs_of(g)) for r in x]
            write_parquet(pd.DataFrame(rows, columns=COL), p); log.info("%d/%d %s %s %d rows", i + 1, len(jobs), mo, s, len(rows))
    log.info("FINISHED %s", json.dumps(api.stats)); print("FINISHED", api.stats)


if __name__ == "__main__":
    main()

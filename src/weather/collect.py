"""Downloads minute-by-minute quotes and trades for the markets in data/march_markets.parquet.
Stop it whenever you like, it picks up where it left off. Doesn't fetch any results."""
from __future__ import annotations

import json
import logging
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from .api import NotFound, kalshi
from .config import DATA_DIR
from .store import write_parquet

log = logging.getLogger("collect")
ORDER = ["KXHIGHNY", "KXHIGHPHIL", "KXHIGHAUS", "KXHIGHTDAL", "KXHIGHMIA", "KXHIGHLAX",
         "KXLOWTNYC", "KXLOWTPHIL", "KXLOWTAUS", "KXLOWTMIA", "KXLOWTLAX", "KXTEMPNYCH"]
CHUNK = 93          # about half a month of one daily series in each file


def f(x):
    return float(x) if x not in (None, "") else float("nan")


def candles(api, m):
    q = {"start_ts": int(m.open_time.timestamp()), "end_ts": int(m.close_time.timestamp()), "period_interval": 1}
    if (q["end_ts"] - q["start_ts"]) / 60 > 4900:
        raise ValueError(f"{m.ticker}: window too long for one request")
    d = api.get(f"/historical/markets/{m.ticker}/candlesticks", q, allow_404=True)
    if not d or not d.get("candlesticks"):
        log.warning("no candles: %s volume %s", m.ticker, m.volume_fp)
        return []
    return [{"ticker": m.ticker, "ts": int(c["end_period_ts"]), "volume": f(c.get("volume")),
             "bid": f(c["yes_bid"]["close"]), "ask": f(c["yes_ask"]["close"])} for c in d["candlesticks"]]


def trades(api, m):
    if not m.volume_fp > 0:
        return []
    try:
        ts = list(api.paginate("/historical/trades", {"ticker": m.ticker, "limit": 1000}, "trades"))
    except NotFound:
        log.warning("no trades: %s volume %s", m.ticker, m.volume_fp)
        return []
    return [{"ticker": m.ticker, "trade_id": t["trade_id"], "time": t["created_time"], "price": f(t["yes_price_dollars"]),
             "count": f(t["count_fp"]), "taker": t["taker_outcome_side"], "block": bool(t.get("is_block_trade"))} for t in ts]


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(DATA_DIR / "collect.log", encoding="utf-8")])
    api = kalshi(180, wait_out_outages=True)
    d = pd.read_parquet(DATA_DIR / "march_markets.parquet")
    for c in ("open_time", "close_time"):
        d[c] = pd.to_datetime(d[c], utc=True, format="ISO8601")
    with ThreadPoolExecutor(12) as ex:
        for s in ORDER:
            g = d[d.series == s].sort_values(["close_time", "ticker"])
            for k in range(0, len(g), CHUNK):
                part = list(g.iloc[k:k + CHUNK].itertuples())
                for name, fn, cols in (("minute", candles, ["ticker", "ts", "volume", "bid", "ask"]),
                                       ("trades", trades, ["ticker", "trade_id", "time", "price", "count", "taker", "block"])):
                    p = DATA_DIR / "march" / name / f"{s}_{k // CHUNK:03d}.parquet"
                    if p.exists():
                        continue
                    rows = [r for x in ex.map(lambda m: fn(api, m), part) for r in x]
                    write_parquet(pd.DataFrame(rows, columns=cols), p)
                    log.info("%s %s %d rows", name, p.stem, len(rows))
    log.info("done %s", json.dumps(api.stats))


if __name__ == "__main__":
    main()

"""Looks at the live order books: how many contracts could you buy at the best price right now? Only looks, never trades."""
import sys; sys.path.insert(0, "src")
import numpy as np, pandas as pd
from weather.api import kalshi
api = kalshi(100); S = ["KXHIGHNY","KXHIGHCHI","KXHIGHMIA","KXHIGHDEN","KXHIGHTDAL","KXLOWTNYC","KXLOWTCHI","KXLOWTAUS","KXLOWTPHIL"]; R = []; shown = False
for s in S:
    for m in api.get("/markets", {"series_ticker": s, "status": "open", "limit": 100})["markets"]:
        b = api.get(f"/markets/{m['ticker']}/orderbook", {"depth": 10}); o = b.get("orderbook_fp") or b.get("orderbook")
        if not shown: print("sample", str(b)[:260]); shown = True
        k = {a: [(float(p), float(q)) for p, q in (o.get(a + "_dollars") or o.get(a) or [])] for a in ("yes", "no")}
        if not k["no"]: continue
        bp, bq = max(k["no"]); ask = 1 - bp; within = sum(q for p, q in k["no"] if p >= bp - .02 - 1e-9); R.append(dict(series=s, kind=s[2:5], ask=ask, size=bq, within2c=within, event=m["event_ticker"]))
d = pd.DataFrame(R); d["price"] = pd.cut(d.ask, [0, .1, .3, .7, .95, 1]); print(pd.Timestamp.now(tz="UTC"), len(d), "markets", d.event.nunique(), "events")
print(d.groupby(["kind", "price"], observed=True).agg(n=("ask", "size"), median_size=("size", "median"), q25=("size", lambda x: x.quantile(.25)), median_within_2c=("within2c", "median")).round(0).to_string())

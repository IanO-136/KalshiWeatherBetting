"""Round 3: lists the validation markets (Apr 1 to Aug 14 2026) and the older ones (up to Oct 31 2025).
Results are saved separately and never printed. Anything in the locked period is thrown away."""
import sys; sys.path[:0] = ["src", "research"]
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from weather.api import kalshi
from weather.config import DATA_DIR
from weather.store import write_parquet
SER = ["KXHIGH"+c for c in ("NY","PHIL","AUS","MIA","LAX","CHI","DEN","TDAL","THOU")] + ["KXLOWT"+c for c in ("NYC","PHIL","AUS","MIA","LAX","CHI","DEN")]
KEEP = ["ticker","event_ticker","open_time","close_time","strike_type","floor_strike","cap_strike","volume_fp","rules_primary"]; OUT = ["result","settlement_value_dollars","expiration_value"]
api = kalshi(180)
def one(s):
    rows, odd = [], 0
    for m in api.paginate("/historical/markets", {"series_ticker": s, "limit": 1000}, "markets"):
        try: day = pd.to_datetime(m["event_ticker"].split("-")[1][:7], format="%y%b%d")
        except (ValueError, IndexError): odd += 1; continue
        per = "validate" if pd.Timestamp("2026-04-01") <= day < pd.Timestamp("2026-08-15") else "older" if day < pd.Timestamp("2025-11-01") else None
        if per: rows.append({**{k: m.get(k) for k in KEEP + OUT}, "series": s, "day": day, "period": per})
    return rows, odd
with ThreadPoolExecutor(8) as ex: res = list(ex.map(one, SER))
print("odd tickers", sum(o for _, o in res)); d = pd.DataFrame([r for x, _ in res for r in x]).drop_duplicates("ticker")
for c in ("volume_fp","floor_strike","cap_strike","settlement_value_dollars"): d[c] = pd.to_numeric(d[c])
for p, g in d.groupby("period"):
    write_parquet(g.drop(columns=OUT), DATA_DIR/f"r3/{p}_markets.parquet"); write_parquet(g[["ticker"]+OUT], DATA_DIR/f"r3/{p}_OUTCOMES_DO_NOT_OPEN.parquet")
    n = g.groupby("event_ticker").ticker.size(); print("\n", p, "markets", len(g), "events", len(n), "events with 6 ranges", int((n == 6).sum()), "days", g.day.nunique())
    q = g.assign(k=g.day.dt.to_period("Q").astype(str) if p == "older" else g.day.dt.strftime("%Y-%m"))
    print(q.pivot_table(index="series", columns="k", values="event_ticker", aggfunc="nunique").fillna(0).astype(int).to_string())
    print("volume per event", (q.groupby("k").volume_fp.sum() / q.groupby("k").event_ticker.nunique()).round(0).to_dict())
    src = q.rules_primary.str.extract("(National Weather|Weather Company|Accu)")[0].fillna("other"); print(pd.crosstab(q.k, src).to_string())

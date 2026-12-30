"""Lists the locked period (Aug 15 to Dec 28 2026). Older markets and recent ones come from different addresses.
Results are saved separately and never printed."""
import sys; sys.path[:0] = ["src"]
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from weather.api import kalshi
from weather.config import DATA_DIR
from weather.store import write_parquet
SER = ["KXHIGH"+c for c in ("NY","PHIL","AUS","MIA","LAX","CHI","DEN","TDAL","THOU")] + ["KXLOWT"+c for c in ("NYC","PHIL","AUS","MIA","LAX","CHI","DEN")]
KEEP = ["ticker","event_ticker","open_time","close_time","strike_type","floor_strike","cap_strike","volume_fp","rules_primary"]; OUT = ["result","settlement_value_dollars","expiration_value"]
api = kalshi(180); print("cutoff", api.get("/historical/cutoff"))
def one(a):
    s, path = a; q = {"series_ticker": s, "limit": 1000}; rows = []
    if path == "/markets": q |= {"min_close_ts": int(pd.Timestamp("2026-08-15", tz="UTC").timestamp()), "max_close_ts": int(pd.Timestamp("2026-12-30", tz="UTC").timestamp())}
    for m in api.paginate(path, q, "markets"):
        try: day = pd.to_datetime(m["event_ticker"].split("-")[1][:7], format="%y%b%d")
        except (ValueError, IndexError): continue
        if pd.Timestamp("2026-08-15") <= day <= pd.Timestamp("2026-12-28"): rows.append({**{k: m.get(k) for k in KEEP + OUT}, "series": s, "day": day, "period": "locked", "src": path, "status": m.get("status")})
    return rows
with ThreadPoolExecutor(8) as ex: d = pd.DataFrame([r for x in ex.map(one, [(s, p) for s in SER for p in ("/historical/markets", "/markets")]) for r in x])
d = d.sort_values("src").drop_duplicates("ticker").reset_index(drop=True)
for c in ("volume_fp","floor_strike","cap_strike","settlement_value_dollars"): d[c] = pd.to_numeric(d[c], errors="coerce")
write_parquet(d.drop(columns=OUT), DATA_DIR/"r3/locked_markets.parquet"); write_parquet(d[["ticker"]+OUT], DATA_DIR/"r3/locked_OUTCOMES_DO_NOT_OPEN.parquet")
n = d.groupby("event_ticker").ticker.size(); print("markets", len(d), "events", len(n), "ranges per event", n.value_counts().to_dict(), "days", d.day.nunique(), d.src.value_counts().to_dict(), d.status.value_counts().to_dict())
print("missing payout", int(d.settlement_value_dollars.isna().sum()), "missing range label", int(d.strike_type.isna().sum())); mo = d.day.dt.strftime("%Y-%m")
print(d.pivot_table(index="series", columns=mo, values="event_ticker", aggfunc="nunique").fillna(0).astype(int).to_string())
print(pd.crosstab(mo, d.rules_primary.str.extract("(National Weather|Weather Company|Accu)")[0].fillna("other")).to_string()); print("volume per event", (d.groupby(mo).volume_fp.sum() / d.groupby(mo).event_ticker.nunique()).round(0).to_dict())
for x in d.sort_values("day").groupby(d.rules_primary.str.contains("Weather Company")).rules_primary.last(): print("RULES:", x)

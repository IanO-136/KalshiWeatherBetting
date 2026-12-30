"""Stage 1: lists the March 2026 markets, reading the date from the ticker. Never saves or prints who won."""
import sys; sys.path.insert(0, "src")
import time
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from weather.api import kalshi
from weather.config import DATA_DIR
from weather.store import write_parquet, write_json
SER = ["KXHIGHNY","KXHIGHPHIL","KXHIGHMIA","KXHIGHLAX","KXHIGHAUS","KXHIGHTDAL","KXHIGHTHOU","KXHIGHHOU",
       "KXLOWTNYC","KXLOWTPHIL","KXLOWTMIA","KXLOWTLAX","KXLOWTAUS","KXLOWTDAL","KXLOWTHOU",
       "KXTEMPNYCH","KXTEMPNYCHS","KXTEMPMIAH"]
KEEP = ["ticker","event_ticker","title","yes_sub_title","open_time","close_time","settlement_ts","status","strike_type",
        "floor_strike","cap_strike","volume_fp","rules_primary","rules_secondary","price_level_structure"]
api = kalshi(150)
write_json(api.get("/historical/cutoff"), DATA_DIR / "cutoff.json")
def one(s):
    t0, rows, seen, first = time.time(), [], 0, None
    lo = int(pd.Timestamp("2026-02-28", tz="UTC").timestamp()); hi = int(pd.Timestamp("2026-04-03", tz="UTC").timestamp())
    for m in api.paginate("/historical/markets", {"series_ticker": s, "limit": 1000}, "markets"):
        seen += 1
        o = m["open_time"]; first = min(first or o, o)
        if "-26MAR" in m["event_ticker"]:
            rows.append({**{k: m.get(k) for k in KEEP}, "series": s})
        elif o < "2026-02-20" and seen > 1000 and rows:   # they come newest first, so we're already past March
            break
    return s, rows, seen, first, time.time() - t0
allr = []
with ThreadPoolExecutor(6) as ex:
    for s, r, n, f, t in ex.map(one, SER):
        v = sum(float(x["volume_fp"] or 0) for x in r)
        print(f"{s:12s} march markets {len(r):6d} events {len({x['event_ticker'] for x in r}):4d} volume {v:12,.0f} | read {n}, earliest open seen {f}, {t:.0f}s", flush=True)
        allr += r
d = pd.DataFrame(allr).drop_duplicates("ticker")
for c in ("volume_fp","floor_strike","cap_strike"): d[c] = pd.to_numeric(d[c])
write_parquet(d, DATA_DIR / "march_markets.parquet")
for s, g in d.groupby("series"):
    x = g.iloc[0]; print("\n##", s, x.ticker, "|", x.title, "|", x.yes_sub_title, "|", x.open_time, x.close_time, x.strike_type, x.price_level_structure, "\n", x.rules_primary, "\n", str(x.rules_secondary)[:900])
print(api.stats)

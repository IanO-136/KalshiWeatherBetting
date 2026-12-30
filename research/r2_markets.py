"""Round 2: lists the markets from Nov 2025 to Mar 2026. The confirmation results go in their own file, which stays shut."""
import sys; sys.path.insert(0, "src")
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from weather.api import kalshi
from weather.config import DATA_DIR
from weather.store import write_parquet
SER = ["KXHIGH"+c for c in ("NY","PHIL","AUS","MIA","LAX","CHI","DEN","TDAL","THOU")] + ["KXLOWT"+c for c in ("NYC","PHIL","AUS","MIA","LAX","CHI","DEN")]
KEEP = ["ticker","event_ticker","open_time","close_time","strike_type","floor_strike","cap_strike","volume_fp","rules_primary"]
OUT = ["result","settlement_value_dollars","expiration_value"]
api = kalshi(180)
def one(s):
    rows = []
    for m in api.paginate("/historical/markets", {"series_ticker": s, "limit": 1000}, "markets"):
        if m["open_time"] < "2025-10-25":
            break
        try: day = pd.to_datetime(m["event_ticker"].split("-")[1][:7], format="%y%b%d")
        except ValueError: continue
        if pd.Timestamp("2025-11-01") <= day <= pd.Timestamp("2026-03-31"):
            rows.append({**{k: m.get(k) for k in KEEP + OUT}, "series": s, "day": day})
    return rows
with ThreadPoolExecutor(8) as ex: d = pd.DataFrame([r for x in ex.map(one, SER) for r in x]).drop_duplicates("ticker")
for c in ("volume_fp","floor_strike","cap_strike","settlement_value_dollars"): d[c] = pd.to_numeric(d[c])
disc = d.day >= "2026-02-01"
write_parquet(d.drop(columns=OUT), DATA_DIR/"r2/markets.parquet")
write_parquet(d.loc[disc, ["ticker"]+OUT], DATA_DIR/"r2/discovery_outcomes.parquet")
write_parquet(d.loc[~disc, ["ticker"]+OUT], DATA_DIR/"r2/confirm_OUTCOMES_DO_NOT_OPEN.parquet")
print(d.groupby(["series", d.day.dt.strftime("%Y-%m")]).agg(n=("ticker","size"), ev=("event_ticker","nunique")).unstack().to_string())
x = d[disc]; print(x.result.value_counts().to_dict(), x.settlement_value_dollars.value_counts().to_dict()); print(x[["ticker","result","expiration_value"]].head(8).to_string())
print("events without exactly one winner", int((x.groupby("event_ticker").settlement_value_dollars.sum()!=1).sum()))
print(d.assign(src=d.rules_primary.str.extract("(National Weather|Weather Company|Accu)")[0]).groupby("src").size().to_dict())

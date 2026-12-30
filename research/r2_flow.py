"""N5: have people been buying warmer or colder over the last 3 hours, in this city and everywhere else?"""
import sys, glob; sys.path.insert(0, "src")
import numpy as np, pandas as pd
f = pd.read_parquet("data/r2/feat_disc.parquet")
m = pd.read_parquet("data/r2/markets.parquet"); m["lo"] = m.floor_strike.where(m.strike_type != "less", -999); m = m.sort_values(["event_ticker", "lo"]); m["j"] = m.groupby("event_ticker").cumcount()
fs = [x for x in glob.glob("data/march/trades/KX[HL]*.parquet") + glob.glob("data/r2/trades/*_2026-0[23].parquet")]
tr = pd.concat([pd.read_parquet(x, columns=["ticker", "time", "price", "count", "taker"]) for x in fs]).merge(m[["ticker", "event_ticker", "j"]], on="ticker")
tr["ts"] = ((pd.to_datetime(tr.time, utc=True, format="ISO8601") - pd.Timestamp(0, tz="UTC")) // pd.Timedelta("1h") + 1) * 3600
s = np.where(tr.taker == "yes", 1, -1) * tr["count"] * np.where(tr.taker == "yes", tr.price, 1 - tr.price)
g = pd.DataFrame(dict(event=tr.event_ticker, ts=tr.ts, sf=s * (tr.j - 2.5), ab=s.abs())).groupby(["event", "ts"]).sum().reset_index()
p = {}
for lag in range(3):
    x = g.assign(ts=g.ts + lag * 3600); p[lag] = x
q = pd.concat(p.values()).groupby(["event", "ts"]).sum().reset_index()
f = f.drop(columns=["flow", "all_flow"], errors="ignore").merge(q, on=["event", "ts"], how="left").fillna({"sf": 0, "ab": 0})
f["flow"] = f.sf / (f.ab + 100)
k = f.groupby(["kind", "day", "hrs"]).flow; f["all_flow"] = (k.transform("sum") - f.flow) / (k.transform("size") - 1).clip(lower=1)
f.drop(columns=["sf", "ab"]).to_parquet("data/r2/feat_flow.parquet"); print("flow ok", f.flow.describe().round(2).to_dict())

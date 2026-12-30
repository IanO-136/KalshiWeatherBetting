"""Goes back over bets we've already scored. What if we were slower? Does the spread or the time of day matter?"""
import sys, numpy as np, pandas as pd
P = sys.argv[1] if len(sys.argv) > 1 else "validate"; fee = lambda p: .07 * p * (1 - p); m = pd.read_parquet(f"data/r3/{P}_markets.parquet").merge(pd.read_parquet(f"data/r3/{P}_OUTCOMES_DO_NOT_OPEN.parquet"), on="ticker")
m["lo"] = m.floor_strike.where(m.strike_type != "less", -999); m = m.sort_values(["event_ticker", "lo"]); m["j"] = m.groupby("event_ticker").cumcount(); K = m.set_index(["event_ticker", "j"])
for rule in ("F1", "F2"):
    t = pd.read_parquet(f"data/wx/bets_{P}_{rule}.parquet"); R = []
    for (s, mo), g in t.groupby(["series", t.day.dt.strftime("%Y-%m")]):
        q = {k: x.sort_values("ts") for k, x in pd.read_parquet(f"data/r3/minute/{s}_{mo}.parquet").groupby("ticker")}
        for b in g.itertuples():
            k = K.loc[(b.event, b.j)]; x = q[k.ticker]; pay = k.settlement_value_dollars if b.yes else 1 - k.settlement_value_dollars; r = {}
            for d in (1, 2, 5, 15, 30, 60):
                y = x[x.ts <= b.ts + 60 * d].iloc[-1]; p = y.ask if b.yes else 1 - y.bid; r[d] = pay - p - fee(p) if 0 < p < 1 else np.nan
            y = x[x.ts <= b.ts].iloc[-1]; r["spr"] = y.ask - y.bid; r["age"] = (b.ts - x[(x.ask != y.ask) & (x.ts <= b.ts)].ts.max()) / 60; r["hrs"] = b.hrs; r["day"] = b.day; r["net"] = r[1]; R.append(r)
    d = pd.DataFrame(R); print(rule, "delay minutes -> average c", {k: round(100 * d[k].mean(), 2) for k in (1, 2, 5, 15, 30, 60)})
    for c, b in (("spr", [0, .03, .06, .12, 1]), ("age", [-1, 1, 5, 30, 1e9]), ("hrs", [-7, 0, 6, 12, 18, 24])): z = d.groupby(pd.cut(d[c], b)).net.agg(["size", "mean"]); print("  by", c, {str(i): (int(x["size"]), round(100 * x["mean"], 1)) for i, x in z.iterrows()})

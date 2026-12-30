"""N10: leave an order at the best bid for 3 hours. We only count it as filled if someone later trades at least
1c past our price. Then hold to the end."""
import sys, glob; sys.path.insert(0, "src")
import numpy as np, pandas as pd
from weather.panel import day_range, dollars
pd.set_option("display.width", 220)
f = pd.read_parquet("data/r2/feat_disc.parquet"); f = f[f.hrs.isin([0, 6, 12, 15, 18]) & (f.spread <= .6)]
m = pd.read_parquet("data/r2/markets.parquet"); m["lo"] = m.floor_strike.where(m.strike_type != "less", -999); m = m.sort_values(["event_ticker", "lo"]); m["j"] = m.groupby("event_ticker").cumcount()
tick = m.set_index(["event_ticker", "j"]).ticker
fs = glob.glob("data/march/trades/KX[HL]*.parquet") + glob.glob("data/r2/trades/*_2026-0[23].parquet")
tr = pd.concat([pd.read_parquet(x, columns=["ticker", "time", "price", "count"]) for x in fs]); tr["s"] = (pd.to_datetime(tr.time, utc=True, format="ISO8601") - pd.Timestamp(0, tz="UTC")) // pd.Timedelta("1s")
T = {k: (g.s.to_numpy(), g.price.to_numpy(), g["count"].to_numpy()) for k, g in tr.sort_values("s").groupby("ticker")}
R = []
for j in range(6):
    tk = tick.reindex(pd.MultiIndex.from_arrays([f.event, np.full(len(f), j)])).to_numpy()
    for t, ev, day, ts, b, a, w, h in zip(tk, f.event, f.day, f.ts, f[f"bid_{j}"], f[f"ask_{j}"], f.win == j, f.hrs):
        if t not in T: continue
        s, p, n = T[t]; i, k = np.searchsorted(s, [ts + 60, ts + 60 + 10800]); p, n = p[i:k], n[i:k]
        for side, q in (("yes", b), ("no", 1 - a)):
            if not .02 <= q <= .98: continue
            hit = p <= b - .01 + 1e-9 if side == "yes" else p >= a + .01 - 1e-9
            won = w if side == "yes" else not w
            R.append((ev, day, ts, h, side, j, q, a - b, bool(hit.any()), .1 * n[hit].sum(), won, won - q))
d = pd.DataFrame(R, columns="event day t hrs side j p spr filled size won net".split()); d.to_parquet("data/r2/maker.parquet")
d["bucket"] = pd.cut(d.p, [0, .05, .15, .3, .5, .7, .85, .98]); print("days", d.day.nunique(), "orders", len(d), "fill rate", round(d.filled.mean(), 3))
o = []
for (s, b), x in d.groupby(["side", "bucket"], observed=True):
    y = x[x.filled]; v = day_range(y, "net")
    o.append(dict(side=s, price=str(b), orders=len(x), fill=100 * x.filled.mean(), all_net=100 * x.net.mean(), n=len(y), net_c=100 * v[0], lo=100 * v[1], hi=100 * v[2], usd_100=dollars(y, "net", "p", "size")))
print(pd.DataFrame(o).round(2).to_string())

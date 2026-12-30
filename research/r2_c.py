"""Round 2: models on the discovery months, always scored on days they didn't see.
Pass 'all' to use everything downloaded so far."""
import sys; sys.path.insert(0, "src")
import numpy as np, pandas as pd
from weather.logit import *
from weather.panel import day_range
pd.set_option("display.width", 220)
f = pd.read_parquet("data/r2/feat_disc.parquet"); f = f[(f.spread <= .6) & f["mean"].notna()].reset_index(drop=True)
NET = [f"{a}_{b}" for a in ("near", "west", "all") for b in ("mv3", "mv12", "yerr")]
SETS = {"market reshaped only": [], "N2 own moves": ["mv3", "mv12"], "N1 network moves": NET[:2] + NET[3:5] + NET[6:8], "N3 yesterday": ["yerr", "near_yerr", "west_yerr", "all_yerr"],
        "N4 high-low": ["other_mv3", "other_mv12"], "N6 gap": ["gap"], "ALL": ["mv3", "mv12", "yerr", "gap", "other_mv3", "other_mv12"] + NET}
R, C = [], []
for name, sig in SETS.items():
    parts = []
    for h, x in f[f.hrs.isin([0, 6, 12, 15, 18])].groupby("hrs"):
        x = x.reset_index(drop=True); Q, W = oos(x, sig); _, M = design(x, [], False); r = np.arange(len(x))
        x["gain"] = np.log(Q[r, x.win]) - np.log(M[r, x.win]); parts.append((x, Q)); C.append(dict(model=name, hrs=h, coef=np.round(W.mean(0), 2)))
    x = pd.concat([a for a, _ in parts], ignore_index=True); Q = np.vstack([q for _, q in parts]); g = day_range(x, "gain")
    for m in (.02, .05, .08):
        t = trades(x, Q, m); v = day_range(t, "net") if len(t) else (np.nan,) * 3
        R.append(dict(model=name, info_gain=1000 * g[0], ig_lo=1000 * g[1], ig_hi=1000 * g[2], margin=m, bets=len(t), days=t.day.nunique(), net_c=100 * v[0], lo=100 * v[1], hi=100 * v[2], ret=100 * t.net.sum() / max(t.p.sum(), 1e-9), price=t.p.mean()))
print("days", f.day.nunique(), "events", f.event.nunique()); print(pd.DataFrame(R).round(1).to_string())
for c in C:
    if c["model"] in ("market reshaped only", "N2 own moves"): print(c)
# N9: just a table by price. Buy a minute later and hold to the end
o = []
for j in range(6):
    for side in ("yes", "no"):
        p = f[f"ask1_{j}"] if side == "yes" else 1 - f[f"bid1_{j}"]; w = (f.win == j) if side == "yes" else (f.win != j)
        o.append(pd.DataFrame(dict(side=side, end=j in (0, 5), hrs=f.hrs, day=f.day, event=f.event, p=p, net=w - p - .07 * p * (1 - p))))
o = pd.concat(o); o = o[(o.p > 0) & (o.p < 1)]; o["bucket"] = pd.cut(o.p, [0, .05, .15, .3, .5, .7, .85, .95, 1])
T = [dict(side=s, bucket=str(b), n=len(x), **dict(zip(("net_c", "lo", "hi"), (100 * v for v in day_range(x, "net"))))) for (s, b), x in o.groupby(["side", "bucket"], observed=True)]
print(pd.DataFrame(T).round(2).to_string())

"""What the other markets are doing at each hour we might bet. Only uses what was known by minute t."""
import numpy as np
import pandas as pd
POS = dict(NY=(40.8, -74), PHIL=(39.9, -75.2), AUS=(30.2, -97.7), DAL=(32.9, -97), HOU=(29.6, -95.3), MIA=(25.8, -80.3), LAX=(33.9, -118.4), CHI=(41.8, -87.8), DEN=(39.8, -104.7))
HOURS = [-6, 0, 6, 12, 15, 18, 21]
C = lambda b: np.column_stack([b - 1.5 + 0, b + .5, b + 2.5, b + 4.5, b + 6.5, b + 8.5])      # middle of each range, pretending the two open ends are 2 degrees wide


def dist(a, b):
    (x, y), (u, v) = POS[a], POS[b]
    return 69 * np.hypot(x - u, (y - v) * np.cos(np.radians((x + u) / 2)))


def build(d, hours=HOURS):
    d = d.sort_values(["event", "ts"]).copy()
    B, A = (d[[f"{k}_{j}" for j in range(6)]].to_numpy() for k in ("bid", "ask"))
    M = (A + B) / 2; P = M / M.sum(1, keepdims=True); c = C(d.base.to_numpy())
    d["mean"] = (P * c).sum(1); d["wid"] = np.sqrt((P * (c - d["mean"].to_numpy()[:, None]) ** 2).sum(1))
    d["err"] = c[np.arange(len(d)), d.win] - d["mean"]
    bad = d.spread > .6; d.loc[bad, "mean"] = np.nan
    g = d.groupby("event")["mean"]; n = 60 // int(np.median(np.diff(d.ts[:20])) / 60)
    for h in (3, 12): d[f"mv{h}"] = d["mean"] - g.shift(h * n)
    # yesterday's market as it looked at t: how far has it moved since this time a day earlier?
    k = d.set_index(["series", "day", "hrs"])["mean"]; k = k[~k.index.duplicated()]
    def at(day, hrs): return k.reindex(pd.MultiIndex.from_arrays([d.series, day, hrs])).to_numpy()
    y = d.day - pd.Timedelta(days=1)
    now = at(y, d.hrs + 24)
    end = d.series.map(lambda s: 4)                       # events finish 4-8h after 00 UTC the next day, so take the last good quote there
    late = d[(d.hrs >= 20)].groupby(["series", "day"])["mean"].last()
    fin = late.reindex(pd.MultiIndex.from_arrays([d.series, y])).to_numpy()
    seen = np.where(d.hrs + 24 >= 32, fin, now)
    d["yerr"] = seen - at(y, d.hrs); d["ylast"] = seen
    f = d[d.hrs.isin(hours)].copy()
    cols = ["mv3", "mv12", "yerr", "wid", "mean"]
    f["gap"] = np.nan
    piv = {(kd, h): x.pivot(index="day", columns="city", values=cols) for (kd, h), x in f.groupby(["kind", "hrs"])}
    out = []
    for (kd, h, ct), x in f.groupby(["kind", "hrs", "city"]):
        p = piv[kd, h]; x = x.set_index("day").copy(); cities = [z for z in p["mean"].columns if z != ct]
        D = np.array([dist(ct, z) for z in cities]); west = np.array([POS[z][1] < POS[ct][1] - 1 for z in cities])
        W = dict(near=np.exp(-D / 250), west=west * np.exp(-D / 900), all=np.ones(len(D)))
        for w, v in W.items():
            for col in ("mv3", "mv12", "yerr"):
                z = p[col][cities].reindex(x.index)
                x[f"{w}_{col}"] = (z.fillna(0) * v).sum(axis=1) / max(v.sum(), .3)
        lw = np.log(p["wid"].clip(lower=.3)); norm = lw - lw.shift(1).rolling(10, min_periods=4).mean()
        x["fear"] = (norm[ct] - norm[cities].mean(axis=1)).reindex(x.index)
        z = p["mean"]; gap = z[ct] - (z[cities] * W["near"]).sum(axis=1, min_count=len(cities)) / W["near"].sum()
        x["gap"] = (gap - gap.shift(1).rolling(10, min_periods=4).mean()).reindex(x.index)
        o = piv.get(("low" if kd == "high" else "high", h))
        for col in ("mv3", "mv12"):
            x["other_" + col] = o[col][ct].reindex(x.index) if o is not None and ct in o[col] else 0.0
        out.append(x.reset_index())
    f = pd.concat(out, ignore_index=True)
    return f

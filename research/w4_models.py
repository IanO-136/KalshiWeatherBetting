"""Discovery, Nov to Mar: do forecasts help us beat the market on days the model hasn't seen?
Checks every 10 minutes, but trains on hourly rows only."""
import sys; sys.path.insert(0, "src")
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
from weather.fmodel import Blend, Forecast, market
from weather.logit import trades
from weather.panel import day_range
pd.set_option("display.width", 230)


def prep(k):
    f = pd.read_parquet(f"data/wx/full_{k}.parquet"); return f[(f.spread <= .6) & f.F.notna() & f.X.notna() & f.hrs.between(-6, 23.9)].sort_values(["ts", "event"]).reset_index(drop=True)


def fold(a):
    f, b = a; e = np.timedelta64(1, "D"); tr = f[((f.day < b[0] - e) | (f.day > b[-1] + e)) & (f.hrs % 1 == 0)]; te = f[f.day.isin(b)]; o = {}
    m = Blend("both").fit(tr); o["market+forecast"] = m.predict(te); o["forecast only"] = m.fc.odds(te); o["market sharpened"] = Blend("sharp").fit(tr).predict(te); return te.index.to_numpy(), o, m.w


def first(t, f): t = t.copy(); t["ts"] = f.loc[t.index, "ts"]; return t.sort_values("ts").drop_duplicates("event")


def table(f, Q, name, margins=(.03, .05, .08, .12)):
    new = (f.ts - f.u).between(0, 1800); fx = f.hrs.isin([0, 6, 12, 15, 18]); out = []
    for lab, mask in (("any time", np.ones(len(f), bool)), ("5 fixed times", fx), ("within 30 min of new forecast", new), ("evening before", f.hrs < 5), ("event day", f.hrs >= 12)):
        g = f[mask]; q = Q[np.asarray(mask)]; g = g.reset_index(drop=True); T = trades(g, q, 0)
        for m in margins:
            t = first(T[T.edge >= m], g)
            if len(t) < 30: continue
            v = day_range(t, "net"); mo = 100 * t.groupby(t.day.dt.strftime("%m")).net.mean()
            out.append(dict(model=name, when=lab, margin=m, bets=len(t), days=t.day.nunique(), net_c=100 * v[0], lo=100 * v[1], hi=100 * v[2], ret=100 * t.net.sum() / t.p.sum(), price=t.p.mean(), yes=t.yes.mean(), high=100 * t[t.kind == "high"].net.mean(), low=100 * t[t.kind == "low"].net.mean(), **mo.round(1).to_dict()))
    return out


if __name__ == "__main__":
    f = prep("nov_mar"); print("rows", len(f), "events", f.event.nunique(), "days", f.day.nunique()); days = np.sort(f.day.unique())
    with ProcessPoolExecutor(6) as ex: R = list(ex.map(fold, [(f, b) for b in np.array_split(days, 6)]))
    Q = {k: np.zeros((len(f), 6)) for k in R[0][1]}
    for i, o, _ in R:
        for k in o: Q[k][i] = o[k]
    print("blend weights (market, end range, forecast), first fold", {k: np.round(v, 2).tolist() for k, v in R[0][2].items()})
    M = market(f); r = np.arange(len(f)); G = f[["day", "kind", "hrs"]].copy(); G["b"] = pd.cut(f.hrs, [-7, 0, 5, 11, 14, 17, 20, 24], right=False)
    for k, q in Q.items(): G[k] = 1000 * (np.log(q[r, f.win]) - np.log(M[r, f.win]))
    G = G[f.hrs % 1 == 0]; print("odds quality against the market (x1000, above 0 = better), with 90% range")
    for (kd, b), g in G.groupby(["kind", "b"], observed=True): print(kd, b, len(g), {k: "%.0f (%.0f,%.0f)" % day_range(g, k) for k in Q})
    T = [x for k, q in Q.items() for x in table(f, q, k)]; T = pd.DataFrame(T); print(T.round(1).to_string()); np.savez_compressed("data/wx/oos_nov_mar.npz", **Q)

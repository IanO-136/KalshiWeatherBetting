"""Adds the weather to the discovery months, then asks two things: is the forecast any better than the market,
and how quickly do prices react when a new forecast comes out?"""
import sys; sys.path.insert(0, "src")
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
from weather.wx import attach
from weather.panel import day_range
def one(a): d, tag = a; c = d.city.iloc[0]; r = lambda n: pd.read_parquet(f"data/wx/{n}_{tag}.parquet"); fc, ob = r("forecast"), r("obs"); return attach(d, fc[fc.city == c], r("pub"), ob[ob.city == c])
def build(k, tag):
    d = pd.read_parquet(f"data/wx/snap_{k}.parquet")
    with ProcessPoolExecutor(5) as ex: x = pd.concat(ex.map(one, [(g, tag) for _, g in d.groupby("city")]), ignore_index=True)
    x.to_parquet(f"data/wx/full_{k}.parquet"); return x
if __name__ == "__main__":
    d = build("nov_mar", "main"); print("rows", len(d), "with forecast", d.F.notna().mean().round(3), "with station floor", d.ext.notna().mean().round(3))
    M = (d[[f"bid_{j}" for j in range(6)]].to_numpy() + d[[f"ask_{j}" for j in range(6)]].to_numpy()) / 2; c = d.base.to_numpy()[:, None] + np.array([-1.5, .5, 2.5, 4.5, 6.5, 8.5])
    d["mean"] = np.where(d.spread <= .6, (M * c).sum(1) / M.sum(1), np.nan); print("missing actual temperature events", d[d.temp.isna()].event.nunique())
    h = d[(d.hrs % 3 == 0) & d["mean"].notna() & d.F.notna() & d.temp.notna()]; print("typical miss in degrees (forecast after removing its average bias)")
    g = h.groupby(["kind", "hrs"]); print(pd.DataFrame(dict(n=g.size(), market=g.apply(lambda x: ((x.temp - x["mean"]) ** 2).mean() ** .5), forecast=g.apply(lambda x: (x.temp - x.F).std()), bias=g.apply(lambda x: (x.temp - x.F).mean()), fc_sd=g.X.mean())).round(2).to_string())
    # what do prices do around each new forecast?
    d = d.sort_values(["event", "ts"]); new = d[(d.txn != d.F1) & d.F1.notna() & (d.ts - d.u < 600)][["event", "ts", "day", "kind", "hrs", "txn", "F1"]]; new["rev"] = (new.txn - new.F1).clip(-4, 4)
    k = d.set_index(["event", "ts"])["mean"]; a = lambda m: k.reindex(pd.MultiIndex.from_arrays([new.event, new.ts + m * 60])).to_numpy()
    print("forecast changes", len(new), "average size", new.rev.abs().mean().round(2)); base = a(0)
    for m in (-180, -120, -60, -30, 0, 10, 20, 30, 60, 120, 180): new[f"m{m}"] = (a(m) - a(-180)) if m <= 0 else a(m) - base
    big = new[new.rev.abs() >= 1]; print("price move per 1 degree of forecast change: before (from 3h earlier) and after it is usable")
    for lab, z in (("all", big), ("high", big[big.kind == "high"]), ("low", big[big.kind == "low"])):
        o = {}
        for m in (-120, -60, -30, 0, 10, 20, 30, 60, 120, 180):
            y = z.dropna(subset=[f"m{m}"]); y = y.assign(v=y[f"m{m}"] * np.sign(y.rev) / y.rev.abs().mean()); v = day_range(y, "v"); o[m] = f"{v[0]:.3f} ({v[1]:.3f},{v[2]:.3f})"
        print(lab, len(z), o)

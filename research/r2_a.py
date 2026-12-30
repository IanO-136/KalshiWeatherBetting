"""Round 2, first look at the discovery months: how wrong are the markets, and are they wrong together?"""
import sys; sys.path.insert(0, "src")
import numpy as np, pandas as pd
from weather.snap import snapshots
d = snapshots("discovery", 60, ["2026-03"]); d.to_parquet("data/r2/snap_mar.parquet"); print(d.shape, d.day.min(), d.day.max())
d["err"] = d.temp - d.mu
g = d[d.hrs.isin([0, 6, 12, 15, 18, 21])]
print("actual minus market centre, and curve width"); print(g.groupby(["kind", "hrs"]).agg(n=("err", "size"), bias=("err", "mean"), rmse=("err", lambda x: (x**2).mean()**.5), sd=("sd", "mean"), spread=("spread", "mean")).round(2).to_string())
x = g[g.hrs == 12].pivot(index="day", columns=["kind", "city"], values="err"); print("same-day error correlation at 12 UTC"); print(x.corr().round(2).to_string())
print("yesterday's error (rows) against today's (cols), 12 UTC"); y = x.shift(1); print(pd.DataFrame({c: y.corrwith(x[c]) for c in x}).round(2).to_string())

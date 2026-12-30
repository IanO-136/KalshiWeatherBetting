"""A closer look at favourites: every hour, buy YES on the priciest range a minute later and hold it."""
import sys; sys.path.insert(0, "src")
import numpy as np, pandas as pd
from weather.panel import day_range
f = pd.read_parquet("data/r2/feat_disc.parquet"); f = f[(f.spread <= .6)].reset_index(drop=True)
g = lambda k: f[[f"{k}_{j}" for j in range(6)]].to_numpy()
M = (g("bid") + g("ask")) / 2; j = M.argmax(1); r = np.arange(len(f))
f["a"], f["p"] = g("ask")[r, j], g("ask1")[r, j]; f["net"] = (f.win == j) - f.p - .07 * f.p * (1 - f.p); f["month"] = f.day.dt.month; f["end"] = np.isin(j, (0, 5))
c = f.base + np.array([-1.5, .5, 2.5, 4.5, 6.5, 8.5])[j]; f["toward"] = np.where(f.mv12.notna(), f.mv12 * np.sign(c - (f["mean"] - f.mv12.fillna(0))), np.nan)
f = f[(f.p < 1) & (f.p > 0)]
def tab(x, by):
    o = [dict(zip(by, k if isinstance(k, tuple) else (k,)), n=len(y), days=y.day.nunique(), price=y.p.mean(), win=100 * (y.net > 0).mean(), **dict(zip(("net_c", "lo", "hi"), (100 * v for v in day_range(y, "net"))))) for k, y in x.groupby(by, observed=True)]
    print(pd.DataFrame(o).round(2).to_string(index=False), "\n")
f["bk"] = pd.cut(f.a, [0, .3, .4, .5, .6, .7, .8, .9, .99]); tab(f, ["bk"])
x = f[f.a.between(.5, .9)]; print("50-90c favourites:"); tab(x, ["hrs"]); tab(x, ["kind", "month"]); tab(x, ["city"]); tab(x, ["end"])
tab(x.assign(fear_hi=np.where(x.fear.isna(), "na", (x.fear > 0).astype(str))), ["fear_hi"]); tab(x.assign(moving=np.where(x.toward.isna(), "na", (x.toward > 0).astype(str))), ["moving"])
y = x.sort_values("ts").drop_duplicates("event"); print("one bet per event, first of the checked hours:"); tab(y, ["month"]); tab(y.assign(all=1), ["all"])

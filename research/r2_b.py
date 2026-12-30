"""Round 2: tries each signal by itself on the discovery months. The t-values treat each day as one group."""
import sys; sys.path.insert(0, "src")
import numpy as np, pandas as pd, glob, os
from weather.snap import snapshots
from weather.feat import build
d = snapshots("discovery", 60); d.to_parquet("data/r2/snap_disc.parquet"); f = build(d); f.to_parquet("data/r2/feat_disc.parquet")
print("events", d.event.nunique(), "days", d.day.nunique(), d.groupby("series").event.nunique().to_dict())
S = ["mv3","mv12","yerr","near_mv3","near_mv12","near_yerr","west_mv3","west_mv12","west_yerr","all_mv3","all_mv12","all_yerr","other_mv3","other_mv12","gap"]
R = []
for (kd, h), x in f.groupby(["kind", "hrs"]):
    for s in S:
        z = x[[s, "err", "day"]].dropna(); 
        if len(z) < 80 or z[s].std() == 0: continue
        u = (z[s] - z[s].mean()) / z[s].std(); e = z.err - z.err.mean()
        b = (u * e).mean(); g = (u * (e - b * u)).groupby(z.day).sum()
        R.append(dict(kind=kd, hrs=h, sig=s, n=len(z), beta=b, t=b * len(z) / np.sqrt((g ** 2).sum())))
r = pd.DataFrame(R); print("degrees of surprise per 1 standard move: t-values"); print(r.pivot(index="sig", columns=["kind", "hrs"], values="t").round(1).reindex(S).to_string())
print(len(r), "tests; |t|>2:", int((r.t.abs() > 2).sum()), "expected by luck", round(.05 * len(r), 1)); print(r.reindex(r.t.abs().sort_values(ascending=False).index).head(10).round(2).to_string())
f["wr"] = f.err ** 2 / f.wid ** 2
print("squared surprise / market's own variance (1 = right width)"); print(f.groupby(["kind", "hrs"]).agg(ratio=("err", lambda e: (e**2).mean()), var=("wid", lambda w: (w**2).mean()), bias=("err", "mean")).assign(q=lambda x: x.ratio / x["var"]).round(2).T.to_string())
z = f.dropna(subset=["fear"]); z = z.assign(b=pd.qcut(z.fear, 4, labels=False)); print("fear quartile: ratio", z.groupby("b").apply(lambda x: (x.err**2).sum() / (x.wid**2).sum()).round(2).to_dict())

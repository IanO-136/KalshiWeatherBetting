"""freeze learns the weights from the discovery months, dry tries out the scoring on those same months,
and confirm is the real thing, run once."""
import sys, json, pathlib; sys.path[:0] = ["src", "research"]
import numpy as np, pandas as pd
from r2_e import load, make, train
from weather.feat import build
from weather.logit import softmax, trades
from weather.panel import day_range
from weather.snap import snapshots
RULES = {"R1": ([], .05), "R2": (["net_calm"], .02)}; FZ = pathlib.Path("research/frozen_r2.json"); mode = sys.argv[1]
if mode == "freeze":
    f = load(); FZ.write_text(json.dumps({k: train(make(f, m)[0], f.win.to_numpy()).tolist() for k, (m, _) in RULES.items()}, indent=1)); print(FZ.read_text()); sys.exit()
if mode == "confirm":
    done = pathlib.Path("reports/r2/CONFIRMED.txt")
    if done.exists(): sys.exit("already used once")
    p = "data/r2/feat_confirm.parquet"; F = build(snapshots("confirm", 60)); F.to_parquet(p); f = None
else: p = "data/r2/feat_disc.parquet"
f = load(p); W = json.loads(FZ.read_text()); out, P = [], {}
for k, (m, mg) in RULES.items():
    X, M = make(f, m); Q = softmax(X @ np.array(W[k])); r = np.arange(len(f)); g = f.assign(g=np.log(Q[r, f.win]) - np.log(M[r, f.win]))
    t = trades(f, Q, mg); t["ts"] = f.loc[t.index, "ts"]; t = t.sort_values("ts").drop_duplicates("event"); t["rule"] = k
    a = t.groupby("day").net.agg(["sum", "count"]).to_numpy(); i = np.random.default_rng(1).integers(0, len(a), (20000, len(a))); s = a[i].sum(1); P[k] = float(((s[:, 0] / s[:, 1]) <= 0).mean())
    v, q = day_range(t, "net"), day_range(g, "g")
    t["stake"] = 4 / t.groupby("day").event.transform("size")
    out.append(dict(rule=k, bets=len(t), days=t.day.nunique(), net_c=100 * v[0], lo=100 * v[1], hi=100 * v[2], ret=100 * t.net.sum() / t.p.sum(), price=t.p.mean(), win=100 * (t.net > 0).mean(), p=P[k], usd_at_4_a_day=(t.stake * t.net / t.p).sum(),
                    gain=1000 * q[0], g_lo=1000 * q[1], g_hi=1000 * q[2])); print(k, "by month", (100 * t.groupby(t.day.dt.strftime("%Y-%m")).net.mean()).round(2).to_dict(), "by kind", (100 * t.groupby("kind").net.mean()).round(2).to_dict())
    if mode == "confirm": t.to_parquet(f"data/r2/confirm_{k}.parquet")
o = sorted(P, key=P.get); h = {o[0]: min(1, 2 * P[o[0]])}; h[o[1]] = max(h[o[0]], P[o[1]])
d = pd.DataFrame(out); d["holm"] = d.rule.map(h); d["PASS"] = (d.net_c >= 1) & (d.holm < .10); txt = f"{mode}: events {f.event.nunique()} days {f.day.nunique()}\n" + d.round(3).T.to_string(); print(txt)
if mode == "confirm": done.write_text(txt)

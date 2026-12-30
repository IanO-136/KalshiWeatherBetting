"""Trying to break R1. Works it out again from the raw prices, then checks slow trading, worse prices,
bet size, and whether a few days did all the work."""
import sys, glob; sys.path.insert(0, "src")
import numpy as np, pandas as pd
pd.set_option("display.width", 200)
w = [1.2925775187301, 0.12428749839887393]
m = pd.read_parquet("data/r2/markets.parquet"); m = m[m.day < "2026-02-01"].merge(pd.read_parquet("data/r2/confirm_OUTCOMES_DO_NOT_OPEN.parquet"), on="ticker")
t = pd.read_parquet("data/r2/confirm_R1.parquet"); f = pd.read_parquet("data/r2/feat_confirm.parquet")
allq = {}
for x in glob.glob("data/r2/minute/*.parquet"):
    if x[-15:-8] < "2026-02": allq.update({k: g.sort_values("ts").set_index("ts") for k, g in pd.read_parquet(x).groupby("ticker")})
def at(tk, ts, c, e):
    s = allq[tk][c]; i = s.index.searchsorted(ts, side="right") - 1
    v = s.iloc[i] if i >= 0 else e; return e if pd.isna(v) else v
fee = lambda p: .07 * p * (1 - p); R = []; why = dict(no_curve=0, wide=0, ok=0)
for ev, g in m.groupby("event_ticker"):
    key = [(-999 if s == "less" else fl) for s, fl in zip(g.strike_type, g.floor_strike)]; g = g.iloc[np.argsort(key)]; tk = list(g.ticker); day0 = int(pd.Timestamp(g.day.iloc[0]).timestamp())
    o, c = (pd.to_datetime(g[k], utc=True, format="ISO8601") for k in ("open_time", "close_time")); usable = False
    for h in (0, 6, 12, 15, 18):
        ts = day0 + h * 3600
        if ts <= o.min().timestamp() or ts >= c.max().timestamp() - 120: continue
        b = np.array([at(k, ts, "bid", 0.) for k in tk]); a = np.array([at(k, ts, "ask", 1.) for k in tk])
        if (a - b).sum() > .6: continue
        usable = True; M = np.clip((a + b) / 2, .004, .996); M /= M.sum(); q = M ** w[0] * np.exp(w[1] * np.array([1, 0, 0, 0, 0, 1])); q /= q.sum()
        ey = np.where((a < 1) & (a > 0), q - a - fee(a), -9); en = np.where(b > 0, b - q - fee(b), -9)
        s, j = ("yes", ey.argmax()) if ey.max() >= en.max() else ("no", en.argmax())
        if max(ey.max(), en.max()) < .05: continue
        win = g.result.iloc[j] == s; r = dict(event=ev, day=g.day.iloc[0], h=h, side=s, j=j)
        for d in (1, 2, 5, 15, 60):
            p = at(tk[j], ts + 60 * d, "ask", 1.) if s == "yes" else 1 - at(tk[j], ts + 60 * d, "bid", 0.); r[f"net{d}"] = win - p - fee(p); r[f"p{d}"] = p
        if not 0 < r["p1"] < 1: continue
        v = allq[tk[j]].volume; r["v5"] = v[(v.index > ts + 60) & (v.index <= ts + 360)].sum(); r["v60"] = v[(v.index > ts + 60) & (v.index <= ts + 3660)].sum(); r["spr"] = a[j] - b[j]; R.append(r); break
    why["ok" if usable else "wide"] += 1
d = pd.DataFrame(R); x = d.merge(t[["event", "net", "p"]], on="event", how="outer", indicator=True)
print("events by reason", why, "| independent bets", len(d), "| match", x._merge.value_counts().to_dict(), "| largest difference", np.abs(x.net1 - x.net).max())
print("delay minutes -> average c", {k: round(100 * d[f"net{k}"].where(d[f"p{k}"] < 1).mean(), 2) for k in (1, 2, 5, 15, 60)}); print("1c worse price", round(100 * d.net1.mean() - 1, 2), "2c worse", round(100 * d.net1.mean() - 2, 2))
print("half in day-ahead", d.groupby("h").net1.agg(["size", "mean"]).round(3).to_dict("index")); print("side", d.side.value_counts().to_dict())
D = d.groupby("day").net1.sum().sort_values(ascending=False); print("total c", round(100 * D.sum()), "without best 3 / 5 / 10 days, average c", [round(100 * d[~d.day.isin(D.index[:k])].net1.mean(), 2) for k in (3, 5, 10)])
print("by spread", d.groupby(pd.cut(d.spr, [0, .02, .04, .08, 1])).net1.agg(["size", "mean"]).round(3).to_dict("index"))
for lab in ("v5", "v60"):
    n = .1 * d[lab]; print(lab, "contracts at 10%: median", n.median(), "share with >=1", round((n >= 1).mean(), 2), "profit at that size, max $4 a day", end=" ")
    for cap in (4, 20, 100):
        tot = 0
        for _, g in d.assign(n=n).sort_values("h").groupby("day"):
            left = cap
            for y in g.itertuples(): k = min(y.n, left / y.p1); tot += k * y.net1; left -= k * y.p1
        print(f"${cap}/day: ${tot:.2f}", end="  ")
    print()
# something simple to compare with: always buy the favourite, the first hour it costs 50-90c
F = f[f.hrs.isin([0, 6, 12, 15, 18]) & (f.spread <= .6)].sort_values("ts"); A = F[[f"ask_{j}" for j in range(6)]].to_numpy(); B = F[[f"bid_{j}" for j in range(6)]].to_numpy(); j = (A + B).argmax(1); r = np.arange(len(F))
F = F.assign(a=A[r, j], p=F[[f"ask1_{i}" for i in range(6)]].to_numpy()[r, j], w=F.win.to_numpy() == j); F = F[F.a.between(.5, .9) & (F.p < 1)].drop_duplicates("event"); n = F.w - F.p - fee(F.p)
print("baseline, buy any 50-90c favourite: bets", len(F), "average c", round(100 * n.mean(), 2))

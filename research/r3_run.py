"""The one-time test of R1. Usage: r3_run.py confirm|validate|older, where confirm is just a practice run.
Everything is scored twice, once by the main code and once straight from the raw files."""
import sys, json, pathlib; sys.path[:0] = ["src", "research"]
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
from weather.config import DATA_DIR
from weather.snap import snapshots
from weather.panel import day_range
W = np.array(json.loads(pathlib.Path("research/frozen_r2.json").read_text())["R1"]); fee = lambda p: .07 * p * (1 - p)


def paths(per):
    r = DATA_DIR / ("r2" if per == "confirm" else "r3")
    return r, r / ("markets.parquet" if per == "confirm" else f"{per}_markets.parquet"), r / f"{per}_OUTCOMES_DO_NOT_OPEN.parquet"


def markets(per):
    m = pd.read_parquet(paths(per)[1])
    if per == "confirm": m = m[m.day < "2026-02-01"]
    if per == "older": m = m[m.day >= "2024-10-01"]
    return m[m.groupby("event_ticker").ticker.transform("size") == 6]


def snap(a): return snapshots(a[0], 60, [a[1]])


def raw(a):                                     # the second opinion: raw prices and plain loops
    per, mo = a; root, _, op = paths(per); m = markets(per); m = m[m.day.dt.strftime("%Y-%m") == mo].merge(pd.read_parquet(op), on="ticker"); R = []; seen = 0
    for s, gs in m.groupby("series"):
        allq = {k: g.sort_values("ts").set_index("ts") for k, g in pd.read_parquet(root / f"minute/{s}_{mo}.parquet").groupby("ticker")}
        def at(tk, ts, c, e):
            x = allq[tk][c]; i = x.index.searchsorted(ts, side="right") - 1; v = x.iloc[i] if i >= 0 else e; return e if pd.isna(v) else v
        for ev, g in gs.groupby("event_ticker"):
            g = g.iloc[np.argsort([(-999 if t == "less" else fl) for t, fl in zip(g.strike_type, g.floor_strike)])]; tk = list(g.ticker)
            if not all(t in allq for t in tk): continue
            seen += 1; d0 = int(pd.Timestamp(g.day.iloc[0]).timestamp()); o, c = (pd.to_datetime(g[k], utc=True, format="ISO8601") for k in ("open_time", "close_time"))
            for h in (0, 6, 12, 15, 18):
                ts = d0 + h * 3600
                if ts <= o.min().timestamp() or ts >= c.max().timestamp() - 120: continue
                b = np.array([at(k, ts, "bid", 0.) for k in tk]); a_ = np.array([at(k, ts, "ask", 1.) for k in tk])
                if (a_ - b).sum() > .6: continue
                M = np.clip((a_ + b) / 2, .004, .996); q = (M / M.sum()) ** W[0] * np.exp(W[1] * np.array([1, 0, 0, 0, 0, 1])); q /= q.sum()
                ey = np.where((a_ < 1) & (a_ > 0), q - a_ - fee(a_), -9); en = np.where(b > 0, b - q - fee(b), -9); yes = ey.max() >= en.max(); j = int((ey if yes else en).argmax())
                if max(ey.max(), en.max()) < .05: continue
                pay = float(g.settlement_value_dollars.iloc[j]); win = pay if yes else 1 - pay; r = dict(event=ev, series=s, day=g.day.iloc[0], h=h, yes=yes, win=win)
                for d in (1, 2, 5, 15, 60):
                    p = at(tk[j], ts + 60 * d, "ask", 1.) if yes else 1 - at(tk[j], ts + 60 * d, "bid", 0.); r[f"p{d}"] = p; r[f"net{d}"] = win - p - fee(p)
                if not 0 < r["p1"] < 1: continue
                v = allq[tk[j]].volume; r["v5"] = v[(v.index > ts + 60) & (v.index <= ts + 360)].sum(); r["v60"] = v[(v.index > ts + 60) & (v.index <= ts + 3660)].sum(); R.append(r); break
    return pd.DataFrame(R), seen


def main(per):
    out = pathlib.Path(f"reports/r3_{per}.txt")
    if per != "confirm" and out.exists(): sys.exit("already used once")
    from r2_e import load, make; from weather.feat import build; from weather.logit import softmax, trades
    m = markets(per); mos = sorted(m.day.dt.strftime("%Y-%m").unique()); L = []; P = lambda *x: (print(*x), L.append(" ".join(map(str, x))))
    with ProcessPoolExecutor(5) as ex: S = ex.map(snap, [(per, x) for x in mos]); Rw = ex.map(raw, [(per, x) for x in mos]); S = pd.concat(S, ignore_index=True); Rw = list(Rw)
    d = pd.concat([x for x, _ in Rw], ignore_index=True); tmp = DATA_DIR / f"r3/feat_{per}.parquet"; build(S).to_parquet(tmp); f = load(tmp)
    X, M = make(f, []); Q = softmax(X @ W); r = np.arange(len(f)); f["g"] = np.log(Q[r, f.win]) - np.log(M[r, f.win])
    t = trades(f, Q, .05); t["ts"] = f.loc[t.index, "ts"]; t = t.sort_values("ts").drop_duplicates("event")
    y = m.merge(pd.read_parquet(paths(per)[2]), on="ticker"); y["lo"] = y.floor_strike.where(y.strike_type != "less", -999); y = y.sort_values(["event_ticker", "lo"]); y["j"] = y.groupby("event_ticker").cumcount()
    pay = y.set_index(["event_ticker", "j"]).settlement_value_dollars.reindex(pd.MultiIndex.from_arrays([t.event, t.j])).to_numpy(); t["net"] = np.where(t.yes, pay, 1 - pay) - t.p - fee(t.p)      # what it really paid
    z = d.merge(t[["event", "net"]], on="event", how="outer", indicator=True)
    a = t.groupby("day").net.agg(["sum", "count"]).to_numpy(); i = np.random.default_rng(1).integers(0, len(a), (20000, len(a))); s = a[i].sum(1); p = float(((s[:, 0] / s[:, 1]) <= 0).mean()); v = day_range(t, "net"); g = day_range(f, "g")
    P(f"== {per}: listed events {m.event_ticker.nunique()}, with quotes {sum(n for _, n in Rw)}, usable {f.event.nunique()}, days {f.day.nunique()}")
    P(f"BETS {len(t)} on {t.day.nunique()} days | average {100*v[0]:.2f}c (90% {100*v[1]:.2f} to {100*v[2]:.2f}) | p {p:.4f} | win {100*(t.net>0).mean():.1f}% at price {t.p.mean():.3f} | return {100*t.net.sum()/t.p.sum():.1f}%")
    if per == "validate": P("VERDICT", "PASS" if v[0] >= .01 and p < .10 else "PROMISING" if v[0] >= .01 else "FAIL")
    if per == "older": P("VERDICT", "PASS" if v[0] >= .01 and p < .05 else "FAIL")
    P("second code: match", z._merge.value_counts().to_dict(), "largest difference", float(np.abs(z.net1 - z.net).max()))
    P(f"odds quality gain x1000: {1000*g[0]:.1f} ({1000*g[1]:.1f} to {1000*g[2]:.1f})")
    mo = d.groupby(d.day.dt.strftime("%Y-%m")).net1.agg(["size", "mean"]); P("by month", {k: (int(x["size"]), round(100 * x["mean"], 1)) for k, x in mo.iterrows()})
    for lab, k in (("kind", np.where(d.series.str.contains("HIGH"), "high", "low")), ("hour", d.h), ("series", d.series), ("yes side", d.yes)): x = d.groupby(k).net1.agg(["size", "mean"]); P("by", lab, {str(q): (int(y["size"]), round(100 * y["mean"], 1)) for q, y in x.iterrows()})
    P("delay minutes", {k: round(100 * d[f"net{k}"].where(d[f"p{k}"] < 1).mean(), 2) for k in (1, 2, 5, 15, 60)})
    D = d.groupby("day").net1.sum().sort_values(ascending=False); P("without best 3/5/10 days", [round(100 * d[~d.day.isin(D.index[:k])].net1.mean(), 2) for k in (3, 5, 10)])
    for lab in ("v5", "v60"):
        n = .1 * d[lab]; o = f"size {lab}: median {n.median():.1f}, >=1 {(n>=1).mean():.2f};"
        for cap in (4, 20, 100):
            tot = 0
            for _, y in d.assign(n=n).sort_values("h").groupby("day"):
                left = cap
                for w in y.itertuples(): k = min(w.n, left / w.p1); tot += k * w.net1; left -= k * w.p1
            o += f" ${cap}/day ${tot:.2f};"
        P(o)
    F = f.sort_values("ts"); q = lambda k: F[[f"{k}_{j}" for j in range(6)]].to_numpy(); j = (q("ask") + q("bid")).argmax(1); r = np.arange(len(F)); F = F.assign(a=q("ask")[r, j], p=q("ask1")[r, j], w=F.win.to_numpy() == j); F = F[F.a.between(.5, .9) & (F.p < 1)].drop_duplicates("event")
    P("baseline, every 50-90c favourite: bets", len(F), "average c", round(100 * (F.w - F.p - fee(F.p)).mean(), 2)); d.to_parquet(DATA_DIR / f"r3/bets_{per}.parquet")
    if per != "confirm": out.write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__": main(sys.argv[1])

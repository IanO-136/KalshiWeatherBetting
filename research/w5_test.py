"""Scores F1 and F2, once per period. Args: freeze | dry | validate | older."""
import sys, pickle, pathlib; sys.path[:0] = ["src", "research"]
import numpy as np, pandas as pd
from w4_models import prep, first
from weather.fmodel import Blend, market
from weather.logit import trades
from weather.panel import day_range
pd.set_option("display.width", 230); FZ = pathlib.Path("research/frozen_f.pkl"); fee = lambda p: .07 * p * (1 - p)


def raw_check(t, per):
    """Work out every bet's price and payout again, straight from the raw files."""
    import glob
    r = "r3" if per in ("validate", "older") else "r2"
    if r == "r3": m = pd.read_parquet(f"data/r3/{per}_markets.parquet").merge(pd.read_parquet(f"data/r3/{per}_OUTCOMES_DO_NOT_OPEN.parquet"), on="ticker")
    else: m = pd.read_parquet("data/r2/markets.parquet").merge(pd.concat([pd.read_parquet("data/r2/discovery_outcomes.parquet"), pd.read_parquet("data/r2/confirm_OUTCOMES_DO_NOT_OPEN.parquet")]), on="ticker")
    m = m[m.event_ticker.isin(t.event)]; m["lo"] = m.floor_strike.where(m.strike_type != "less", -999); m = m.sort_values(["event_ticker", "lo"]); m["j"] = m.groupby("event_ticker").cumcount(); K = m.set_index(["event_ticker", "j"])
    net, vol = [], []
    for (s, mo), g in t.groupby(["series", t.day.dt.strftime("%Y-%m")]):
        fs = glob.glob(f"data/{r}/minute/{s}_{mo}.parquet") or glob.glob(f"data/march/minute/{s}_*.parquet"); q = {k: x.sort_values("ts") for k, x in pd.concat(map(pd.read_parquet, fs)).groupby("ticker")}
        for b in g.itertuples():
            k = K.loc[(b.event, b.j)]; x = q[k.ticker]; y = x[x.ts <= b.ts + 60].iloc[-1]; p = y.ask if b.yes else 1 - y.bid; pay = k.settlement_value_dollars if b.yes else 1 - k.settlement_value_dollars
            net.append((b.Index, pay - p - fee(p))); v = x[(x.ts > b.ts + 60) & (x.ts <= b.ts + 360)].volume.sum(); w = x[(x.ts > b.ts + 60) & (x.ts <= b.ts + 3660)].volume.sum(); vol.append((b.Index, v, w))
    return pd.Series(dict(net)), pd.DataFrame(vol, columns=["i", "v5", "v60"]).set_index("i")


def score(per):
    k = {"dry": "nov_mar"}.get(per, per); f = prep(k); B = pickle.loads(FZ.read_bytes()); L = []; P = lambda *x: (print(*x), L.append(" ".join(map(str, x))))
    P(f"== {per}: events {f.event.nunique()} days {f.day.nunique()} {f.day.min().date()} to {f.day.max().date()}"); M = market(f); r = np.arange(len(f)); h = f.hrs % 1 == 0; S = {}
    for n, m in B.items():
        q = m.predict(f); g = f[["day"]].assign(g=1000 * (np.log(q[r, f.win]) - np.log(M[r, f.win])))[h]; P(f"odds quality {n}: %.1f (%.1f to %.1f)" % day_range(g, "g")); S[n] = trades(f, q, .0)
    ps = {}
    for rule, mg in (("F1", .08), ("F2", .12)):
        for n in B:
            t = first(S[n][S[n].edge >= mg], f); chk, vol = raw_check(t, per); d = t.assign(net=chk.reindex(t.index)); diff = (t.net - d.net).abs(); a = d.groupby("day").net.agg(["sum", "count"]).to_numpy(); i = np.random.default_rng(1).integers(0, len(a), (20000, len(a))); s = a[i].sum(1); p = float(((s[:, 0] / s[:, 1]) <= 0).mean()); v = day_range(d, "net")
            P(f"\n{rule if n == 'both' else rule + ' margin, sharpening only (comparison)'}: bets {len(d)} days {d.day.nunique()} | average {100*v[0]:.2f}c (90% {100*v[1]:.2f} to {100*v[2]:.2f}) | p {p:.4f} | win {100*(d.net>0).mean():.0f}% at {d.p.mean():.2f} | raw-file check: differs in {int((diff>1e-9).sum())}")
            if n == "both": ps[rule] = (v[0], p)
            P("  month", (100 * d.groupby(d.day.dt.strftime("%Y-%m")).net.mean()).round(1).to_dict(), "| kind", {a: (len(b), round(100 * b.net.mean(), 1)) for a, b in d.groupby("kind")})
            D = d.groupby("day").net.sum().sort_values(ascending=False); P("  without best 3/5/10 days", [round(100 * d[~d.day.isin(D.index[:z])].net.mean(), 1) for z in (3, 5, 10)], "| 2c worse price", round(100 * v[0] - 2, 1))
            z = d.join(vol); o = []
            for lab in ("v5", "v60"):
                for cap in (4, 20):
                    tot = 0
                    for _, g in z.groupby("day"):
                        left = cap
                        for b in g.sort_values("ts").itertuples(): c = min(.1 * getattr(b, lab), left / b.p); tot += c * b.net; left -= c * b.p
                    o.append(f"{lab} ${cap}/day ${tot:.0f}")
            P("  size: median contracts at 10%% of 5 min %.1f, of 60 min %.1f |" % (.1 * z.v5.median(), .1 * z.v60.median()), ", ".join(o))
            if n == "both" and per != "dry": d.join(vol).to_parquet(f"data/wx/bets_{per}_{rule}.parquet")
    o = sorted(ps, key=lambda x: ps[x][1]); holm = {o[0]: min(1, 2 * ps[o[0]][1])}; holm[o[1]] = max(holm[o[0]], ps[o[1]][1]); lim = .10 if per != "older" else .05
    for k in ("F1", "F2"): P(f"VERDICT {k}: average {100*ps[k][0]:.2f}c, corrected p {holm[k]:.4f} ->", "PASS" if ps[k][0] >= .01 and holm[k] < lim else "FAIL")
    return "\n".join(L)


if __name__ == "__main__":
    a = sys.argv[1]
    if a == "freeze":
        f = prep("nov_mar"); f = f[f.hrs % 1 == 0]; FZ.write_bytes(pickle.dumps({"both": Blend("both").fit(f), "sharp": Blend("sharp").fit(f)})); print("frozen", FZ.stat().st_size)
    else:
        out = pathlib.Path(f"reports/wx/{a}.txt")
        if a != "dry" and out.exists(): sys.exit("already used once")
        x = score(a); out.write_text(x, encoding="utf-8")

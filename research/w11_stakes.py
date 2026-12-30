"""What happens if we bet more on the 12c rule (F2)? Args: validate | older | locked.
'locked' also gives the final pass or fail, and only runs once.
Prices and payouts come straight from the raw minute files. We can't know how many contracts we'd really
have got, so there are three guesses:
  quick   10% of what trades in the 5 minutes after buying time, at the first price
  patient 10% of each minute's trading for 60 minutes, only while the price is no worse than the first price, at that minute's price
  book    a guess from looking at the live order books ONCE: up to 10 contracts at the first price, then up to
          40 more at 2c worse, no matter how much is trading"""
import sys, pickle, pathlib; sys.path[:0] = ["src", "research"]
import numpy as np, pandas as pd
CAPS = (4, 20, 100, 500, 2000); fee = lambda p: .07 * p * (1 - p)


def fills(t, per):
    m = pd.read_parquet(f"data/r3/{per}_markets.parquet").merge(pd.read_parquet(f"data/r3/{per}_OUTCOMES_DO_NOT_OPEN.parquet"), on="ticker"); m = m[m.event_ticker.isin(t.event)]
    m["lo"] = m.floor_strike.where(m.strike_type != "less", -999); m = m.sort_values(["event_ticker", "lo"]); m["j"] = m.groupby("event_ticker").cumcount(); K = m.set_index(["event_ticker", "j"]); out = []
    for (s, mo), g in t.groupby(["series", t.day.dt.strftime("%Y-%m")]):
        q = {k: x.sort_values("ts") for k, x in pd.read_parquet(f"data/r3/minute/{s}_{mo}.parquet").groupby("ticker")}
        for b in g.itertuples():
            k = K.loc[(b.event, b.j)]; x = q[k.ticker]; T, V = x.ts.to_numpy(), x.volume.fillna(0).to_numpy(); P = (x.ask if b.yes else 1 - x.bid).to_numpy(); pay = k.settlement_value_dollars if b.yes else 1 - k.settlement_value_dollars
            at = lambda s_: P[np.searchsorted(T, s_, side="right") - 1]; t0 = b.ts + 60; p0 = at(t0); vol = lambda a, c: V[(T > a) & (T <= c)].sum()
            L = {"quick": [(p0, .1 * vol(t0, t0 + 300))], "patient": [], "book": [(p0, 10.)] + ([(p0 + .02, 40.)] if p0 + .02 < 1 else [])}
            for i in range(60):
                a = t0 + 60 * i; pi = at(a); v = vol(a, a + 60)
                if v > 0 and 0 < pi <= p0 + 1e-9: L["patient"].append((pi, .1 * v))
            out.append(dict(event=b.event, day=b.day, ts=b.ts, kind=b.kind, p=p0, pay=pay, net=pay - p0 - fee(p0), **L))
    return pd.DataFrame(out).sort_values("ts", kind="stable")


def money(z, days):
    """Spend each day's limit on bets as they show up, buying in time order."""
    R = []
    for how in ("quick", "patient", "book"):
        for cap in CAPS:
            D = pd.DataFrame(0., index=days, columns=["won", "spent"]); left = {}
            for b in z.itertuples():
                r = left.get(b.day, float(cap))
                for p, n in getattr(b, how):
                    c = min(n, r / (p + fee(p))); r -= c * (p + fee(p)); D.loc[b.day, "won"] += c * (b.pay - p - fee(p)); D.loc[b.day, "spent"] += c * (p + fee(p))
                left[b.day] = r
            w = D.won.to_numpy(); c = np.r_[0, w.cumsum()]; i = np.random.default_rng(1).integers(0, len(w), (10000, len(w))); lo, hi = np.percentile(w[i].sum(1), [5, 95])
            R.append(dict(buying=how, max_per_day=cap, profit=w.sum(), low=lo, high=hi, per_month=w.sum() / len(w) * 30.4, return_pct=100 * w.sum() / max(D.spent.sum(), 1e-9), most_spent_in_a_day=D.spent.max(), usual_spent_on_bet_days=D.spent[D.spent > 0].median(), worst_day=w.min(), worst_slide=(np.maximum.accumulate(c) - c).max()))
    return pd.DataFrame(R)


def summary(z, name, P):
    a = z.groupby("day").net.agg(["sum", "count"]).to_numpy(); i = np.random.default_rng(1).integers(0, len(a), (20000, len(a))); s = a[i].sum(1); r = s[:, 0] / s[:, 1]; v = z.net.mean(); p = float((r <= 0).mean()); lo, hi = np.percentile(r, [5, 95])
    P(f"\n{name}: bets {len(z)} on {z.day.nunique()} days | average {100*v:.2f}c (90% {100*lo:.2f} to {100*hi:.2f}) | p {p:.4f} | won {100*(z.net>0).mean():.0f}% at average price {z.p.mean():.2f}")
    d = z.groupby("day").net.sum().sort_values(ascending=False); P("  month", (100 * z.groupby(z.day.dt.strftime("%Y-%m")).net.mean()).round(1).to_dict(), "| bets", z.groupby(z.day.dt.strftime("%Y-%m")).size().to_dict())
    P("  kind", {k: (len(b), round(100 * b.net.mean(), 1)) for k, b in z.groupby("kind")}, "| without best 3/5/10 days", [round(100 * z[~z.day.isin(d.index[:k])].net.mean(), 1) for k in (3, 5, 10)]); return v, p


if __name__ == "__main__":
    per = sys.argv[1]; out = pathlib.Path(f"reports/wx/stakes_{per}.txt"); L = []; P = lambda *x: (print(*x), L.append(" ".join(map(str, x)))); pd.set_option("display.width", 250)
    if per == "locked" and out.exists(): sys.exit("already used once")
    from w4_models import prep, first
    from weather.logit import trades
    f = prep(per); days = np.sort(f.day.unique()); P(f"== {per}: events {f.event.nunique()} days {len(days)} {str(days[0])[:10]} to {str(days[-1])[:10]}")
    B = pickle.loads(pathlib.Path("research/frozen_f.pkl").read_bytes()); pick = lambda n: (lambda S: first(S[S.edge >= .12], f))(trades(f, B[n].predict(f), 0.))
    t = pick("both"); z = fills(t, per)
    if per != "locked": o = pd.read_parquet(f"data/wx/bets_{per}_F2.parquet"); P("same bets as the recorded test:", sorted(o.event) == sorted(z.event), "| same average:", abs(o.net.mean() - z.net.mean()) < 1e-9)
    v, p = summary(z, "F2, 12c", P); summary(fills(pick("sharp"), per), "12c, sharpening only (comparison, not judged)", P)
    if per == "locked": P(f"VERDICT F2: average {100*v:.2f}c, p {p:.4f} ->", "PASS" if v >= .01 and p < .05 else "FAIL"); z.drop(columns=["quick", "patient", "book"]).to_parquet("data/wx/bets_locked_F2.parquet")
    P("\ndollars over the whole period (low/high = 90% range)\n" + money(z, days).round(1).to_string(index=False)); out.write_text("\n".join(L), encoding="utf-8")

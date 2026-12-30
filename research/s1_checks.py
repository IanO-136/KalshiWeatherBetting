"""The four Stage 1 checks, described in EXPERIMENTS.md. Usage: s1_checks.py A|B|C|D"""
import sys; sys.path.insert(0, "src")
import numpy as np, pandas as pd
from scipy_free import table, fit, probs           # noqa: our own helper, in research/scipy_free.py
from weather.panel import *
from weather.panel import load_events
from weather.config import DATA_DIR
from weather.store import write_parquet
pd.set_option("display.width", 220); pd.set_option("display.float_format", lambda x: f"{x:.2f}")
HIGH = ["KXHIGHNY", "KXHIGHPHIL", "KXHIGHAUS", "KXHIGHTDAL", "KXHIGHMIA", "KXHIGHLAX"]
LOW = ["KXLOWTNYC", "KXLOWTPHIL", "KXLOWTAUS", "KXLOWTMIA", "KXLOWTLAX"]


def summary(d, name, col="net", cost="cost", size="size"):
    if not len(d):
        return dict(what=name, n=0, days=0)
    m, lo, hi = day_range(d, col)
    return dict(what=name, n=len(d), days=d.day.nunique(), avg_c=100 * m, lo_c=100 * lo, hi_c=100 * hi,
                win=100 * (d[col] > 0).mean(), median_size=d[size].median(), usd_100=dollars(d, col, cost, size),
                usd_4=dollars(d, col, cost, size, 4.0))


def check_a():
    R, tot = [], 0
    for s in HIGH + LOW:
        for e in load_events(s):
            sell, buy = set_margins(e.bid, e.ask); tot += len(e.ts)
            v = np.concatenate([[0], np.cumsum(e.vol.min(1))])
            for side, m in (("sell", sell), ("buy", buy)):
                for th in (0.0, .01):
                    for a, n in runs(m > 1e-9 if th == 0 else m >= th - 1e-9):
                        if a + 1 >= len(m):
                            continue
                        nx = m[a + 1]
                        c = (len(e.lo) - e.bid[a + 1].sum() if side == "sell" else e.ask[a + 1].sum())
                        R.append(dict(series=s, event=e.event, day=e.day, t=e.ts[a], side=side, th=th, mins=n, now=m[a],
                                      net=nx if np.isfinite(nx) else 0.0, gone=not nx > 0, cost=c,
                                      size=.1 * next_volume(e.vol, a).min(), before_open10=a < 10))
    d = pd.DataFrame(R); write_parquet(d, DATA_DIR / "derived/a.parquet")
    print("event-minutes", tot)
    out = []
    for th in (0.0, .01):
        for side in ("sell", "buy", "both"):
            x = d[(d.th == th) & ((d.side == side) | (side == "both"))]
            r = summary(x, f"{side}, margin>={th}")
            if len(x):
                r |= dict(now_c=100 * x.now.mean(), gone_1min=100 * x.gone.mean(), med_mins=x.mins.median(), p90_mins=x.mins.quantile(.9),
                          pct_minutes=100 * x.mins.sum() / tot, first10=100 * x.before_open10.mean(), has_size=100 * (x["size"] >= 1).mean())
                k = x[x.net > 0]; r["usd_if_only_good"] = dollars(k, "net", "cost", "size")
            out.append(r)
    print(pd.DataFrame(out).to_string())
    print(d[d.th == .01].groupby("series").agg(n=("net", "size"), now=("now", "mean"), net=("net", "mean"), mins=("mins", "median")).to_string())


def check_b():
    R = []
    for s in HIGH + LOW:
        for e in load_events(s):
            i = np.arange(4, len(e.ts) - 2, 5)
            mid = (e.bid + e.ask) / 2
            shape = e.lo - e.lo[1]                      # every event is laid out the same way, and table() checks that
            ok = (e.ask[i] < 1).any(1) & (e.bid[i] > 0).any(1) & ((e.ask[i] - e.bid[i]).sum(1) <= .60)
            i = i[ok]
            if not len(i):
                continue
            q = np.column_stack([fit(mid[i], shape, leave=j)[:, j] for j in range(len(e.lo))])
            b, a = e.bid[i], e.ask[i]
            ey, es = q - a - fee(a), b - q - fee(b)
            for th in (.02, .05):
                for side, x in (("yes", ey), ("no", es)):
                    for j in range(len(e.lo)):
                        last = -10**9
                        for k in np.flatnonzero((x[:, j] >= th) & (a[:, j] < 1) & (b[:, j] > 0)):
                            t = i[k]
                            if t - last < 60:
                                continue
                            last = t; p = e.ask[t + 1, j] if side == "yes" else 1 - e.bid[t + 1, j]
                            if not 0 < p < 1:
                                continue
                            r = dict(series=s, event=e.event, day=e.day, t=e.ts[t], th=th, side=side, j=j, edge=x[k, j], cost=p,
                                     size=.1 * next_volume(e.vol, t)[j], hours_left=(e.ts[-1] - e.ts[t]) / 3600)
                            for h in (15, 60, 240):
                                u = min(t + 1 + h, len(e.ts) - 1)
                                val = mid[u, j] if side == "yes" else 1 - mid[u, j]
                                ex = e.bid[u, j] if side == "yes" else 1 - e.ask[u, j]
                                r[f"m{h}"] = val - p - fee(p); r[f"x{h}"] = ex - fee(ex) - p - fee(p)
                            R.append(r)
    d = pd.DataFrame(R); write_parquet(d, DATA_DIR / "derived/b.parquet")
    out = [summary(d[d.th == th], f"gap>={th} {'value' if c == 'm' else 'real exit'} {h}m", f"{c}{h}")
           for th in (.02, .05) for c in "mx" for h in (15, 60, 240)]
    x = d[d.th == .05]
    out += [summary(x[x.side == z], f"main, {z} side", "m60") for z in ("yes", "no")]
    out += [summary(x[x.hours_left > 24], "main, day before", "m60"), summary(x[x.hours_left <= 24], "main, on the day", "m60")]
    print(pd.DataFrame(out).to_string())


def check_c():
    hourly = load_events("KXTEMPNYCH")
    hi = {e.day: e for e in load_events("KXHIGHNY")}; lo = {e.day: e for e in load_events("KXLOWTNYC")}
    R, tot = [], 0
    for h in hourly:
        for kind, D in (("high", hi), ("low", lo)):
            e = D.get(h.day)
            if e is None:
                continue
            _, ih, ie = np.intersect1d(h.ts, e.ts, return_indices=True)
            if not len(ih):
                continue
            hv = h.vol[ih]; ev = e.vol[ie]
            for j, X in enumerate(h.lo):                # the hourly market pays if it's X or warmer
                if kind == "high":                      # so the day's high must be at least X too
                    k = e.lo <= X; k = e.lo >= e.lo[k].max(); hp = h.bid[ih, j]          # sell the hourly, buy the matching high ranges
                else:                                   # the hourly didn't pay, so it was X-1 or colder, and so was the day's low
                    k = e.hi >= X - 1; k = e.hi <= e.hi[k].min(); hp = 1 - h.ask[ih, j]
                if k.all():
                    continue
                A = e.ask[ie][:, k]; B = e.bid[ie][:, ~k]
                viabuy = np.where((A < 1).all(1), A.sum(1) + fee(A).sum(1), np.inf)
                viasell = 1 - B.sum(1) + fee(B).sum(1)
                m = np.where(hp > 0, hp - fee(hp) - np.minimum(viabuy, viasell), -np.inf); tot += (hp > 0).sum()
                for th in (0.0, .01):
                    for a, n in runs(m > 1e-9 if th == 0 else m >= th):
                        if a + 1 < len(m):
                            sz = .1 * min(next_volume(hv, a)[j], next_volume(ev, a)[k].min())
                            R.append(dict(day=h.day, event=h.event, X=X, kind=kind, t=h.ts[ih[a]], th=th, mins=n, now=m[a],
                                          net=m[a + 1] if np.isfinite(m[a + 1]) else 0.0, cost=1.0, size=sz))
    print("hourly events", len(hourly), "days", len({h.day for h in hourly}), "market-minutes compared", tot)
    d = pd.DataFrame(R)
    if not len(d):
        print("no contradictions"); return
    write_parquet(d, DATA_DIR / "derived/c.parquet")
    print(pd.DataFrame([summary(d[(d.th == th) & (d.kind == k)], f"{k} margin>={th}") | dict(med_mins=d[(d.th == th) & (d.kind == k)].mins.median(),
          now_c=100 * d[(d.th == th) & (d.kind == k)].now.mean()) for th in (0., .01) for k in ("high", "low")]
          + [summary(d[d.th == .01], "MAIN both")]).to_string())


def implied(e):
    mid = (e.bid + e.ask) / 2
    c = np.where(np.isinf(e.lo), e.hi - .5, np.where(np.isinf(e.hi), e.lo + .5, (e.lo + e.hi) / 2))
    s = mid.sum(1); ok = ((e.ask - e.bid).sum(1) <= .30) & (s > .5)
    return np.where(ok, mid @ c / np.maximum(s, .01), np.nan), mid


def check_d():
    P = [("NY-PHIL high", "KXHIGHNY", "KXHIGHPHIL"), ("PHIL-NY high", "KXHIGHPHIL", "KXHIGHNY"), ("AUS-DAL high", "KXHIGHAUS", "KXHIGHTDAL"),
         ("DAL-AUS high", "KXHIGHTDAL", "KXHIGHAUS"), ("NY-PHIL low", "KXLOWTNYC", "KXLOWTPHIL"), ("PHIL-NY low", "KXLOWTPHIL", "KXLOWTNYC"),
         ("control MIA-LA high", "KXHIGHMIA", "KXHIGHLAX"), ("control LA-MIA high", "KXHIGHLAX", "KXHIGHMIA"),
         ("control LA-PHIL high", "KXHIGHLAX", "KXHIGHPHIL"), ("control LA-DAL high", "KXHIGHLAX", "KXHIGHTDAL")]
    ev = {s: {e.day: (e, *implied(e)) for e in load_events(s)} for s in {x for p in P for x in p[1:]}}
    R = []
    for name, a, b in P:
        for day in ev[a].keys() & ev[b].keys():
            (ea, ma, _), (eb, mb, midb) = ev[a][day], ev[b][day]
            _, ia, ib = np.intersect1d(ea.ts, eb.ts, return_indices=True)
            x, y = ma[ia], mb[ib]
            dx, dy = x[5:] - x[:-5], y[5:] - y[:-5]
            for th in (.5, 1.0):
                last = -10**9
                for t in np.flatnonzero((np.abs(dx) >= th) & (np.abs(dy) < .25 * np.abs(dx))) + 5:
                    if t - last < 60 or t + 2 >= len(ib):
                        continue
                    last = t; u = ib[t]; g = dx[t - 5]
                    p0 = fit(midb[u:u + 1], eb.lo - eb.lo[1], shift=np.array([0.0]))[0]
                    p1 = fit(midb[u:u + 1], eb.lo - eb.lo[1], shift=np.array([g]))[0]
                    j = int(np.argmax(np.abs(p1 - p0))); yes = p1[j] > p0[j]
                    p = eb.ask[u + 1, j] if yes else 1 - eb.bid[u + 1, j]
                    if not 0 < p < 1:
                        continue
                    r = dict(pair=name, day=day, t=eb.ts[u], th=th, jump=g, cost=p, size=.1 * next_volume(eb.vol, u)[j])
                    for h in (1, 2, 5, 15, 60):
                        w = min(u + 1 + h, len(eb.ts) - 1)
                        val = midb[w, j] if yes else 1 - midb[w, j]
                        ex = eb.bid[w, j] if yes else 1 - eb.ask[w, j]
                        base = midb[u + 1, j] if yes else 1 - midb[u + 1, j]
                        r[f"move{h}"] = val - base; r[f"m{h}"] = val - p - fee(p); r[f"x{h}"] = ex - fee(ex) - p - fee(p)
                    R.append(r)
    d = pd.DataFrame(R); write_parquet(d, DATA_DIR / "derived/d.parquet")
    out = []
    for th in (.5, 1.0):
        for lab, z in (("neighbour", d[~d.pair.str.startswith("control")]), ("control", d[d.pair.str.startswith("control")])):
            z = z[z.th == th]
            for h in (1, 2, 5, 15, 60):
                r = summary(z, f"{lab} jump>={th} {h}m", f"m{h}")
                if len(z):
                    r |= dict(follow_c=100 * z[f"move{h}"].mean(), real_exit_c=100 * z[f"x{h}"].mean())
                out.append(r)
    print(pd.DataFrame(out).to_string())
    z = d[d.th == 1.0]; print(z.groupby("pair").agg(n=("m15", "size"), days=("day", "nunique"), follow15=("move15", lambda x: 100 * x.mean()), net15=("m15", lambda x: 100 * x.mean())).to_string())


if __name__ == "__main__":
    print("== check", sys.argv[1]); {"A": check_a, "B": check_b, "C": check_c, "D": check_d}[sys.argv[1]]()

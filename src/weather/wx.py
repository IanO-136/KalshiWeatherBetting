"""Adds forecasts and station readings to the price snapshots, using only what anyone could have seen by that minute."""
import numpy as np
import pandas as pd
LST = dict(NY=5, PHIL=5, MIA=5, AUS=6, DAL=6, HOU=6, CHI=6, DEN=7, LAX=8)      # hours behind UTC in standard time, which is what the official weather day runs on
S = lambda x: (pd.to_datetime(x).dt.tz_localize(None) - pd.Timestamp(0)) // pd.Timedelta("1s")


def usable_runs(fc, pub):
    p = pub.assign(run=S(pub.runtime), u=S(pub["pub"].dt.tz_localize(None)) if pub["pub"].notna().any() else np.nan)
    p["u"] = np.where(pub["pub"].notna(), p.u + 300, p.run + 3 * 3600)
    f = fc.copy(); f["run"] = S(f.runtime); f["ft"] = S(f.ftime); return f.merge(p[["run", "u"]].drop_duplicates("run"), on="run")


def attach(d, fc, pub, obs):
    f = usable_runs(fc, pub); out = []
    x = f[f.txn.notna()].copy(); h = x.ft % 86400 // 3600; x = x[h.isin([0, 12])]; h = x.ft % 86400 // 3600
    x["kind"] = np.where(h == 0, "high", "low"); x["ds"] = np.where(h == 0, x.ft - 86400, x.ft - 43200)
    X = {k: g.sort_values(["u", "run"]) for k, g in x.groupby(["city", "kind", "ds"])}
    o = obs.copy(); o["v"] = S(o.valid); O = {c: g.sort_values("v") for c, g in o.groupby("city")}
    for c, dc in d.groupby("city"):
        ob = O[c].dropna(subset=["tmpf"]); v, tv = ob.v.to_numpy(), ob.tmpf.to_numpy(float)
        t = np.sort(dc.ts.unique()); i = np.searchsorted(v + 600, t, side="right") - 1; tmp = np.where(i >= 0, tv[np.maximum(i, 0)], np.nan)
        # the hourly forecast as it stood after each run: use the newest run for the hours it covers, older ones for the rest
        z = f[(f.city == c) & f.tmp.notna()]; h0 = int(z.ft.min()); nh = int((z.ft.max() - h0) // 3600) + 1; cur = np.full(nh, np.nan); curves, us = [], []; runs = []
        for (u, r), g in z.sort_values(["u", "run", "ft"]).groupby(["u", "run"]):
            if runs and r < max(runs): continue                       # an old run that came out late shouldn't replace a newer one
            ft = g.ft.to_numpy(); hh = np.arange((ft[0] - h0) // 3600, (ft[-1] - h0) // 3600 + 1); cur = cur.copy(); cur[hh] = np.interp(hh * 3600 + h0, ft, g.tmp.to_numpy(float)); curves.append(cur); us.append(u); runs.append(r)
        K = np.array(curves); us = np.array(us); kr = np.searchsorted(us, t, side="right") - 1; res = np.full(len(t), np.nan)
        for k in range(len(t)):
            if i[k] < 0 or kr[k] < 0 or t[k] - v[i[k]] > 3 * 3600: continue
            x = (v[i[k]] - h0) / 3600; j = int(x)
            if 0 <= j < nh - 1: res[k] = tv[i[k]] - (K[kr[k], j] * (1 - x + j) + K[kr[k], j + 1] * (x - j))
        R = pd.DataFrame(dict(ts=t, resid=res, temp_now=tmp, kr=kr))
        for (kind, day), g in dc.groupby(["kind", "day"]):
            ds = int((day - pd.Timestamp(0)).total_seconds()); g = g.sort_values("ts").merge(R, on="ts", how="left"); ts = g.ts.to_numpy()
            for col in ("F", "X", "F1", "F2", "u"): g[col] = np.nan
            z = X.get((c, kind, ds))
            if z is not None:
                z = z[z.run >= z.run.cummax()].drop_duplicates("run"); a = np.searchsorted(z.u.to_numpy(), ts, side="right") - 1
                for col, arr, s in (("F", z.txn, 0), ("X", z.xnd, 0), ("F1", z.txn, 1), ("F2", z.txn, 2), ("u", z.u, 0)):
                    g[col] = np.where(a - s >= 0, arr.to_numpy(float)[np.maximum(a - s, 0)], np.nan)
            t0 = ds + LST[c] * 3600; w = (v >= t0) & (v < t0 + 86400); vv, tt = v[w] + 600, tv[w]; sgn = 1 if kind == "high" else -1
            six = O[c]["max_tmpf_6hr" if kind == "high" else "min_tmpf_6hr"].to_numpy(float); sv = O[c].v.to_numpy(); w = ~np.isnan(six) & (sv - 6 * 3600 - 600 >= t0) & (sv < t0 + 86400)
            vv, tt = np.r_[vv, sv[w] + 600], np.r_[tt, six[w]]; k = np.argsort(vv, kind="stable"); vv, cm = vv[k], np.maximum.accumulate(sgn * tt[k]) if len(k) else tt
            a = np.searchsorted(vv, ts, side="right") - 1
            g["ext"] = np.where(a >= 0, sgn * cm[np.maximum(a, 0)], np.nan) if len(vv) else np.nan       # highest (or lowest) so far in the official day
            # the hourly curve's high (or low) for the whole official day, and for just the hours still to come
            lo_h, hi_h = (t0 - h0) // 3600, (t0 + 86400 - h0) // 3600; full, rem = np.full(len(ts), np.nan), np.full(len(ts), np.nan); q = g.kr.to_numpy()
            for k in range(len(ts)):
                if q[k] < 0: continue
                y = K[q[k], max(lo_h, 0):hi_h + 1]; n = max(lo_h, int(np.ceil((ts[k] - h0) / 3600)))
                if len(y) and not np.isnan(y).all(): full[k] = sgn * np.nanmax(sgn * y)
                y = K[q[k], max(n, 0):hi_h + 1]
                if n <= hi_h and len(y) and not np.isnan(y).all(): rem[k] = sgn * np.nanmax(sgn * y)
            g["txn"] = g.F; g["full"], g["rem"] = full, rem
            g["F"] = sgn * np.fmax(sgn * g.F, sgn * g.full)           # the day's forecast the way Kalshi counts it, midnight to midnight
            out.append(g)
    return pd.concat(out, ignore_index=True)

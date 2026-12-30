"""Takes a picture of every event at regular times: prices, a fitted curve and how it turned out."""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from .config import DATA_DIR
from .panel import bounds, carry
sys.path.insert(0, str(Path(__file__).parents[2] / "research"))
from scipy_free import GRID, table  # noqa: E402


def fit_params(p, shape):
    Q = table(shape); out = np.empty(len(p), int)
    for a in range(0, len(p), 5000):
        out[a:a + 5000] = np.argmin((Q ** 2).sum(1) - 2 * p[a:a + 5000] @ Q.T, axis=1)
    return GRID[out, 0], GRID[out, 1]


def snapshots(period, step=30, months=None):
    """One row per event and time t, with prices at t (when we decide) and a minute later (when we'd buy)."""
    new = period in ("validate", "older", "locked"); root = DATA_DIR / ("r3" if new else "r2")
    m = pd.read_parquet(root / (f"{period}_markets.parquet" if new else "markets.parquet"))
    f = {"discovery": "discovery_outcomes", "confirm": "confirm_OUTCOMES_DO_NOT_OPEN"}.get(period, f"{period}_OUTCOMES_DO_NOT_OPEN")
    if not new: m = m[(m.day >= "2026-02-01") == (period == "discovery")]
    if months: m = m[m.day.dt.strftime("%Y-%m").isin(months)]
    m = m.merge(pd.read_parquet(root / f"{f}.parquet"), on="ticker")
    for c in ("open_time", "close_time"): m[c] = pd.to_datetime(m[c], utc=True, format="ISO8601")
    rows = []
    for (s, mo), g in m.groupby(["series", m.day.dt.strftime("%Y-%m")]):
        p = root / f"minute/{s}_{mo}.parquet"
        files = [p] if p.exists() else sorted((DATA_DIR / "march/minute").glob(f"{s}_*.parquet")) if mo == "2026-03" else []
        if not files: continue
        q = {t: x.sort_values("ts") for t, x in pd.concat([pd.read_parquet(z) for z in files]).groupby("ticker")}
        for ev, e in g.groupby("event_ticker"):
            b = [bounds(x) for x in e.itertuples()]; o = np.argsort([x[0] for x in b]); e = e.iloc[o]; b = np.array(b)[o]
            if len(e) != 6 or not all(t in q for t in e.ticker): continue
            t0 = int(e.open_time.min().timestamp()); t1 = int(e.close_time.max().timestamp())
            ts = np.arange((t0 // (step * 60) + 1) * step * 60, t1 - 120, step * 60)
            z = {}
            for lab, off in (("", 0), ("1", 60)):
                z["bid" + lab] = np.column_stack([np.nan_to_num(carry(q[t].ts.to_numpy(), q[t].bid.to_numpy(), ts + off, 0.0)) for t in e.ticker])
                z["ask" + lab] = np.column_stack([np.nan_to_num(carry(q[t].ts.to_numpy(), q[t].ask.to_numpy(), ts + off, 1.0), nan=1.0) for t in e.ticker])
            mid = (z["bid"] + z["ask"]) / 2; mu, sd = fit_params(mid, b[:, 0] - b[1, 0])
            mean = mid / mid.sum(1, keepdims=True) @ np.r_[b[0, 1] - .5, b[1:5].mean(1), b[5, 0] + .5]
            rows.append(pd.DataFrame(dict(series=s, event=ev, day=e.day.iloc[0], ts=ts, mu=mu + b[1, 0], sd=sd, mean=mean, base=b[1, 0],
                        spread=(z["ask"] - z["bid"]).sum(1), temp=pd.to_numeric(e.expiration_value, errors="coerce").iloc[0], left=(t1 - ts) / 3600,
                        win=int(np.argmax(e.settlement_value_dollars.to_numpy())),
                        **{f"{k}_{j}": v[:, j] for k, v in z.items() for j in range(6)})))
    d = pd.concat(rows, ignore_index=True)
    d["kind"] = np.where(d.series.str.startswith("KXHIGH"), "high", "low")
    d["city"] = d.series.str.replace("KXHIGHT(?=DAL|HOU)|KXHIGH|KXLOWT", "", regex=True).replace({"NYC": "NY"})
    d["utc"] = (d.ts % 86400) / 3600; d["hrs"] = (d.ts - d.day.astype("datetime64[ns]").astype("int64") // 10**9) / 3600  # hours since 00:00 UTC on the event day
    return d

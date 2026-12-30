"""Lays each event out as a grid, minutes down and ranges across, holding the bid, ask and contracts traded."""
from __future__ import annotations

from collections import namedtuple

import numpy as np
import pandas as pd

from .config import DATA_DIR

Event = namedtuple("Event", "series event day ts bid ask vol lo hi tickers")   # lo and hi are whole degrees and both count as inside


def fee(p):
    return 0.07 * p * (1 - p)


def bounds(m):
    if m.strike_type == "greater":
        return np.floor(m.floor_strike) + 1, np.inf
    if m.strike_type == "less":
        return -np.inf, np.ceil(m.cap_strike) - 1
    if m.strike_type == "between":
        return m.floor_strike, m.cap_strike
    raise ValueError(m.strike_type)


def carry(ts, x, grid, empty):
    """The latest value we'd have seen at each time, or `empty` if there was no quote yet."""
    i = np.searchsorted(ts, grid, side="right") - 1
    return np.where(i >= 0, x[np.maximum(i, 0)], empty)


def load_events(series):
    meta = pd.read_parquet(DATA_DIR / "march_markets.parquet")
    meta = meta[meta.series == series].copy()
    for c in ("open_time", "close_time"):
        meta[c] = pd.to_datetime(meta[c], utc=True, format="ISO8601")
    files = sorted((DATA_DIR / "march" / "minute").glob(f"{series}_*.parquet"))
    q = {t: g.sort_values("ts") for t, g in pd.concat([pd.read_parquet(f) for f in files]).groupby("ticker")}
    tr = pd.concat([pd.read_parquet(f) for f in sorted((DATA_DIR / "march" / "trades").glob(f"{series}_*.parquet"))])
    tr = tr[~tr.block.astype(bool)]
    end = (pd.to_datetime(tr.time, utc=True, format="ISO8601").dt.floor("min") + pd.Timedelta(minutes=1))
    tr = tr.assign(ts=(end - pd.Timestamp(0, tz="UTC")) // pd.Timedelta(seconds=1))
    vols = {t: g.groupby("ts")["count"].sum() for t, g in tr.groupby("ticker")}
    out = []
    for ev, g in meta.groupby("event_ticker"):
        b = [bounds(m) for m in g.itertuples()]
        order = np.argsort([x[0] for x in b])
        g, b = g.iloc[order], [b[i] for i in order]
        t0 = int(g.open_time.min().timestamp()) // 60 * 60 + 60
        grid = np.arange(t0, int(g.close_time.max().timestamp()) + 1, 60)
        bid, ask, vol = (np.zeros((len(grid), len(g))) for _ in range(3))
        ask += 1
        for j, t in enumerate(g.ticker):
            if t in q:
                x = q[t]
                bid[:, j] = np.nan_to_num(carry(x.ts.to_numpy(), x.bid.to_numpy(), grid, 0.0), nan=0.0)
                ask[:, j] = np.nan_to_num(carry(x.ts.to_numpy(), x.ask.to_numpy(), grid, 1.0), nan=1.0)
            if t in vols:
                vol[:, j] = vols[t].reindex(grid).fillna(0).to_numpy()
        day = pd.to_datetime(ev.split("-")[1][:7], format="%y%b%d")
        out.append(Event(series, ev, day, grid, bid, ask, vol, np.array([x[0] for x in b]), np.array([x[1] for x in b]),
                         list(g.ticker)))
    return out


def runs(mask):
    """Where each unbroken run of True starts, and how long it is."""
    d = np.diff(np.concatenate([[0], np.asarray(mask, int), [0]]))
    a, b = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    return list(zip(a, b - a))


def next_volume(vol, i, minutes=5):
    return vol[i + 1:i + 1 + minutes].sum(0)


def set_margins(bid, ask):
    """Guaranteed profit per set after fees, for (selling every range that has a bid, buying every range).
    -inf means it can't be done."""
    sell = bid.sum(1) - 1 - fee(bid).sum(1)
    buy = np.where((ask < 1).all(1), 1 - ask.sum(1) - fee(ask).sum(1), -np.inf)
    return sell, buy


def day_range(df, col, n=2000, seed=0):
    """The average and its 90% range, found by reshuffling whole days."""
    g = df.groupby("day")[col].agg(["sum", "count"]).to_numpy()
    if not len(g):
        return np.nan, np.nan, np.nan
    i = np.random.default_rng(seed).integers(0, len(g), (n, len(g)))
    s = g[i].sum(1)
    return df[col].mean(), *np.quantile(s[:, 0] / s[:, 1], [.05, .95])


def dollars(df, profit, cost, size, cap=100.0):
    """Profit for the month if we risk at most `cap` dollars a day, taking bets as they come."""
    tot = 0.0
    for _, g in df.sort_values("t").groupby("day"):
        left = cap
        for p, c, s in zip(g[profit], g[cost], g[size]):
            n = min(s, left / max(c, .01))
            tot += n * p
            left -= n * c
    return tot

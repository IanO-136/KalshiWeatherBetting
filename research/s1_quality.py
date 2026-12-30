"""Is the data any good? Also redoes check A from the raw files with plain loops, sharing no code with the original."""
import sys, glob
import numpy as np, pandas as pd
R = lambda k, s="*": pd.concat([pd.read_parquet(f).assign(series=f.replace("\\", "/").split("/")[-1].rsplit("_", 1)[0]) for f in glob.glob(f"data/march/{k}/{s}_*.parquet")])
m = pd.read_parquet("data/march_markets.parquet"); m = m[m.series != "KXHIGHTHOU"]
if sys.argv[1] == "quality":
    q = R("minute"); t = R("trades")
    m["tv"] = m.ticker.map(t.groupby("ticker")["count"].sum()).fillna(0); m["cv"] = m.ticker.map(q.groupby("ticker").volume.sum()).fillna(0)
    m["has_q"] = m.ticker.isin(set(q.ticker))
    print(m.groupby("series").agg(markets=("ticker", "size"), no_quotes=("has_q", lambda x: (~x).sum()), volume=("volume_fp", "sum"), trades=("tv", "sum"), candles=("cv", "sum")).to_string())
    print("markets where trades differ from volume by >1%:", int(((m.tv - m.volume_fp).abs() > .01 * m.volume_fp).sum()))
    print("duplicate trades", t.trade_id.duplicated().sum(), "block trades", int(t.block.sum()), "| quotes: bid>ask", int((q.bid > q.ask).sum()), "missing", int(q[["bid", "ask"]].isna().any(axis=1).sum()), "rows", len(q), "trades", len(t))
    print("events without exactly 6 ranges", int((m[m.series != "KXTEMPNYCH"].groupby("event_ticker").size() != 6).sum()))
else:
    s = sys.argv[1]; q = R("minute", s); n1 = n5 = tot = 0; S = []
    for ev, tk in m[m.series == s].groupby("event_ticker").ticker:
        x = q[q.ticker.isin(tk)]; b = x.pivot(index="ts", columns="ticker", values="bid"); a = x.pivot(index="ts", columns="ticker", values="ask")
        o = pd.to_datetime(m[m.event_ticker == ev].open_time).min(); c = pd.to_datetime(m[m.event_ticker == ev].close_time).max()
        g = pd.date_range(o.floor("min") + pd.Timedelta("1min"), c, freq="1min").astype("datetime64[ns, UTC]"); g = ((g - pd.Timestamp(0, tz="UTC")) // pd.Timedelta("1s")).to_numpy()
        ix = np.union1d(g, b.index); b = b.reindex(ix).ffill().fillna(0).loc[g]; a = a.reindex(ix).ffill().fillna(1).loc[g]
        sell = (b - .07 * b * (1 - b)).sum(axis=1) - 1; buy = 1 - (a + .07 * a * (1 - a)).sum(axis=1)
        if len(b.columns) < len(tk): buy[:] = -1
        buy[(a >= 1).any(axis=1)] = -1
        tot += len(g)
        for z in (sell.to_numpy(), buy.to_numpy()):
            hit = z >= .01 - 1e-9; st = np.flatnonzero(hit & ~np.r_[False, hit[:-1]]); st = st[st + 1 < len(z)]; nx = z[st + 1]
            S += [v if v > -1 else 0 for v in nx]
    print(f"{s}: minutes {tot}, gaps >=1c {len(S)}, average one minute later {100*np.mean(S) if S else 0:.3f}c")

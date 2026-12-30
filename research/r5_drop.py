"""Drops any locked events Kalshi hasn't paid out yet."""
import pandas as pd
P="data/r3/locked_markets.parquet"; m=pd.read_parquet(P); o=pd.read_parquet("data/r3/locked_OUTCOMES_DO_NOT_OPEN.parquet")
bad=m[m.ticker.isin(o[o.settlement_value_dollars.isna()].ticker)].event_ticker.unique(); m[~m.event_ticker.isin(bad)].to_parquet(P); print("left out",list(bad),"now",m[~m.event_ticker.isin(bad)].event_ticker.nunique())

"""Adds the weather to the older snapshots. Only prints how complete the data is, never how the bets did."""
import sys; sys.path[:0] = ["src", "research"]
from w3_study import build
import pandas as pd
if __name__ == "__main__":
    d = build("older", "older"); C = ["F", "X", "ext", "resid", "rem", "txn"]; w = lambda z: z[(z.hrs >= -6) & (z.hrs <= 23.9)]
    a = w(d); b = w(pd.read_parquet("data/wx/full_validate.parquet")); print("events", d.event.nunique(), "| share present, older vs validation"); print(pd.DataFrame({"older": a[C].notna().mean(), "validate": b[C].notna().mean()}).round(3).T.to_string())
    print("events per month", d.groupby(d.day.dt.strftime("%Y-%m")).event.nunique().to_dict()); print("typical spread total, older vs validation", a.spread.median().round(3), b.spread.median().round(3))

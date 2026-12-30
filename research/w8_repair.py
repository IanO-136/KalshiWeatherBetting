"""Some older markets are missing their range labels, so this fills them in from the ticker and the rules text.
Never looks at results, and keeps the original file."""
import pathlib, shutil, numpy as np, pandas as pd
P = pathlib.Path("data/r3/older_markets.parquet"); R = P.with_name("older_markets_raw.parquet")
if not R.exists(): shutil.copy2(P, R)
m = pd.read_parquet(R); inp = m.day.between("2024-10-01", "2025-10-31")
g = m.ticker.str.extract(r"-([BT])(-?\d+(?:\.\d+)?)$"); k, v = g[0], g[1].astype(float)
t = m.rules_primary.fillna("").str.lower()
ty = pd.Series(np.select([k == "B", (k == "T") & t.str.contains(r"greater than|above"), (k == "T") & t.str.contains(r"less than|below")], ["between", "greater", "less"], ""), m.index)
fl = pd.Series(np.select([ty == "between", ty == "greater"], [v - .5, v], np.nan), m.index); cp = pd.Series(np.select([ty == "between", ty == "less"], [v + .5, v], np.nan), m.index)
eq = lambda a, b: (a == b) | (a.isna() & b.isna())
known = m.strike_type.notna() & inp; ok = (ty == m.strike_type) & eq(fl, m.floor_strike) & eq(cp, m.cap_strike)
print("period markets", int(inp.sum()), "labelled", int(known.sum()), "method agrees", int(ok[known].sum()))
print(m[known & ~ok][["ticker", "strike_type", "floor_strike", "cap_strike"]].head(10).to_string())
miss = m.strike_type.isna() & inp; print("missing in period", int(miss.sum()), "events", m[miss].event_ticker.nunique(), m[miss].groupby(["series", m.day.dt.strftime("%Y-%m")]).size().to_dict(), "filled types", ty[miss].value_counts().to_dict())
print(m[miss][["ticker", "rules_primary"]].head(3).to_string())
fill = miss & (ty != ""); m.loc[fill, "strike_type"] = ty[fill]; m.loc[fill, "floor_strike"] = fl[fill]; m.loc[fill, "cap_strike"] = cp[fill]
# the six ranges in each fixed event should fit together with no gaps or overlaps
bad = []
for e, x in m[m.event_ticker.isin(m[miss].event_ticker)].groupby("event_ticker"):
    a = x[x.strike_type == "between"].sort_values("floor_strike"); lo, hi = x[x.strike_type == "less"].cap_strike, x[x.strike_type == "greater"].floor_strike
    if len(x) != 6 or len(lo) != 1 or len(hi) != 1 or lo.iloc[0] != a.floor_strike.iloc[0] or hi.iloc[0] != a.cap_strike.iloc[-1] or (a.floor_strike.to_numpy()[1:] != a.cap_strike.to_numpy()[:-1] + 1).any(): bad.append(e)
print("repaired events that do not tile", len(bad), bad[:5])
if ok[known].all() and not bad and (ty[miss] != "").all(): m.to_parquet(P); print("SAVED")
else: print("NOT SAVED")

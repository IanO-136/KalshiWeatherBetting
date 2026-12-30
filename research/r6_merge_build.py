"""Puts the locked prices in with the rest, then builds the snapshots and adds the weather.
Only prints how complete the data is, never how the bets did."""
import sys, pathlib, shutil, subprocess; sys.path[:0] = ["src", "research"]
import pandas as pd
if __name__ == "__main__":
    M, L, K = (pathlib.Path("data/r3") / x for x in ("minute", "minute_locked", "minute_aug_before_locked")); K.mkdir(exist_ok=True); m = pd.read_parquet("data/r3/locked_markets.parquet"); fs = sorted(L.glob("*.parquet"))
    if len(fs) != 80: sys.exit(f"only {len(fs)} of 80 files")
    vol, seen = {}, set()
    for p in fs:
        x = pd.read_parquet(p); seen |= set(x.ticker); vol.update(x.groupby("ticker").volume.sum().to_dict()); q = M / p.name
        if p.stem.endswith("2026-08"):
            if not (K / p.name).exists(): shutil.copy2(q, K / p.name)                # hang on to the original August file
            o = pd.read_parquet(K / p.name); assert not set(o.ticker) & set(x.ticker); x = pd.concat([o, x], ignore_index=True)
        x.to_parquet(q)
    v = m.ticker.map(vol); print("markets", len(m), "without quotes", len(set(m.ticker) - seen), "| volume differs from Kalshi total by over 1%:", int(((v - m.volume_fp).abs() > .01 * m.volume_fp.clip(lower=1)).sum()))
    subprocess.run([sys.executable, "research/w2_snap.py", "locked"], check=True)
    from w3_study import build
    d = build("locked", "locked"); C = ["F", "X", "ext", "resid", "rem", "txn"]; w = lambda z: z[(z.hrs >= -6) & (z.hrs <= 23.9)]; a, b = w(d), w(pd.read_parquet("data/wx/full_validate.parquet"))
    print("share present, locked vs validation\n", pd.DataFrame({"locked": a[C].notna().mean(), "validate": b[C].notna().mean()}).round(3).T.to_string()); print("events per month", d.groupby(d.day.dt.strftime("%Y-%m")).event.nunique().to_dict(), "| typical total spread", round(a.spread.median(), 3), round(b.spread.median(), 3))

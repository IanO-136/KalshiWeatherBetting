"""Builds the 10-minute snapshots, several months at once. Arg: nov_mar | validate | older | locked."""
import sys; sys.path.insert(0, "src")
from concurrent.futures import ProcessPoolExecutor
import pandas as pd
from weather.snap import snapshots
def one(a): return snapshots(a[0], 10, [a[1]])
if __name__ == "__main__":
    k = sys.argv[1]; J = [("confirm", m) for m in ("2025-11", "2025-12", "2026-01")] + [("discovery", m) for m in ("2026-02", "2026-03")]
    if k == "validate": J = [("validate", f"2026-0{i}") for i in range(4, 9)]
    if k == "older": J = [("older", str(m)) for m in pd.period_range("2024-10", "2025-10", freq="M")]
    if k == "locked": J = [("locked", f"2026-{i:02d}") for i in range(8, 13)]
    with ProcessPoolExecutor(5) as ex: d = pd.concat(ex.map(one, J), ignore_index=True)
    d.to_parquet(f"data/wx/snap_{k}.parquet"); print(k, d.shape, d.event.nunique(), "events", d.day.min(), d.day.max())

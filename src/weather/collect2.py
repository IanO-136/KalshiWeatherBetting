"""Round 2 download: quotes and trades, starting with the discovery months.
Safe to stop and restart. Reuses the March files we already have."""
import json, logging
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from .api import kalshi
from .collect import candles, trades
from .config import DATA_DIR
from .store import write_parquet
log = logging.getLogger("collect2")
COLS = {"minute": ["ticker", "ts", "volume", "bid", "ask"], "trades": ["ticker", "trade_id", "time", "price", "count", "taker", "block"]}


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=[logging.FileHandler(DATA_DIR / "collect2.log", encoding="utf-8")])
    api = kalshi(180, wait_out_outages=True)
    d = pd.read_parquet(DATA_DIR / "r2/markets.parquet")
    for c in ("open_time", "close_time"):
        d[c] = pd.to_datetime(d[c], utc=True, format="ISO8601")
    have = {f.stem.rsplit("_", 1)[0] for f in (DATA_DIR / "march/minute").glob("*.parquet")}
    d["month"] = d.day.dt.strftime("%Y-%m")
    jobs = []
    for (mo, s), g in d.groupby(["month", "series"]):
        if mo == "2026-03" and s in have:
            continue
        disc = mo >= "2026-02"
        for name in COLS:
            jobs.append(((not disc, name == "trades", mo if disc else "~" + mo, s), name, mo, s, g))
    jobs.sort(key=lambda j: j[0])
    fn = {"minute": candles, "trades": trades}
    with ThreadPoolExecutor(12) as ex:
        for i, (_, name, mo, s, g) in enumerate(jobs):
            p = DATA_DIR / "r2" / name / f"{s}_{mo}.parquet"
            if p.exists():
                continue
            rows = [r for x in ex.map(lambda m: fn[name](api, m), list(g.itertuples())) for r in x]
            write_parquet(pd.DataFrame(rows, columns=COLS[name]), p)
            log.info("%d/%d %s %s %s %d rows", i + 1, len(jobs), name, mo, s, len(rows))
    log.info("done %s", json.dumps(api.stats))


if __name__ == "__main__":
    main()

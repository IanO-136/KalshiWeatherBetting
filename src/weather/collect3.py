"""Round 3 download: minute quotes for the validation months, then the older history. Safe to stop and restart."""
import json, logging
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from .api import kalshi
from .collect import candles
from .config import DATA_DIR
from .store import write_parquet
log = logging.getLogger("collect3")


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=[logging.FileHandler(DATA_DIR / "collect3.log", encoding="utf-8")])
    api = kalshi(190, wait_out_outages=True)
    with ThreadPoolExecutor(14) as ex:
        for per in ("validate", "older"):
            d = pd.read_parquet(DATA_DIR / f"r3/{per}_markets.parquet")
            if per == "older":
                d = d[(d.day >= "2024-10-01") & (d.groupby("event_ticker").ticker.transform("size") == 6)]
            for c in ("open_time", "close_time"): d[c] = pd.to_datetime(d[c], utc=True, format="ISO8601")
            jobs = list(d.groupby([d.day.dt.strftime("%Y-%m"), "series"]))
            for i, ((mo, s), g) in enumerate(jobs):
                p = DATA_DIR / f"r3/minute/{s}_{mo}.parquet"
                if p.exists(): continue
                rows = [r for x in ex.map(lambda m: candles(api, m), list(g.itertuples())) for r in x]
                write_parquet(pd.DataFrame(rows, columns=["ticker", "ts", "volume", "bid", "ask"]), p); log.info("%s %d/%d %s %s %d rows", per, i + 1, len(jobs), mo, s, len(rows))
            log.info("FINISHED %s %s", per, json.dumps(api.stats))


if __name__ == "__main__":
    main()

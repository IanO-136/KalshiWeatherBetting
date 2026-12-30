"""Stage 1: lists the weather series, with just their names, volume and fee type."""
import sys; sys.path.insert(0, "src")
import pandas as pd
from weather.api import kalshi
from weather.config import DATA_DIR
from weather.store import write_parquet
api = kalshi(150)
s = [x for x in api.get("/series", {"include_volume": "true"})["series"] if x.get("category") == "Climate and Weather"]
d = pd.DataFrame([{k: x.get(k) for k in ("ticker", "title", "frequency", "fee_type", "fee_multiplier", "volume_fp", "settlement_sources", "contract_terms_url")} for x in s])
d["volume_fp"] = d.volume_fp.astype(float); d["settlement_sources"] = d.settlement_sources.astype(str)
write_parquet(d, DATA_DIR / "series.parquet")
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 90)
q = d[d.ticker.str.contains("TEMP|HIGH|LOW") & (d.volume_fp > 0)].sort_values("volume_fp", ascending=False)
print(len(d), d.fee_type.value_counts().to_dict(), d.fee_multiplier.value_counts().to_dict())
print(q[["ticker", "title", "frequency", "volume_fp", "settlement_sources"]].head(90).to_string())

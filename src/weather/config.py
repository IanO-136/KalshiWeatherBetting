"""Settings used all over the project. We picked the date split before comparing any price with a result."""
from pathlib import Path

import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_DIR / "data"
REPORTS_DIR = PROJECT_DIR / "reports"
KALSHI_BASE = "https://external-api-read.kalshi.com/trade-api/v2"
DOWNLOAD_TOKENS_PER_S = 150.0     # Kalshi's limit is 200 a second

EXPLORE_END = pd.Timestamp("2026-04-01", tz="UTC")    # up to, but not including
LOCK_START = pd.Timestamp("2026-08-15", tz="UTC")

import numpy as np, pandas as pd
from weather.fmodel import Forecast


def frame(n, ext=np.nan, kind="high"):
    r = np.random.default_rng(0); F = r.normal(50, 5, n); return pd.DataFrame(dict(kind=kind, hrs=10., city="NY", F=F, F1=F, txn=F, X=2., resid=0., rem=np.nan, ext=ext, temp=np.round(F + 1 + r.normal(0, 2, n)), base=np.round(F) - 3))


def test_learns_bias_and_width_and_odds_match_frequency():
    f = frame(8000); m = Forecast().fit(f); mu, sd = m.mean_sd(f); assert abs((mu - f.F).mean() - 1) < .1 and abs(sd.mean() - 2) < .1
    P = m.odds(f); assert np.allclose(P.sum(1), 1); j = np.clip(np.floor((f.temp - f.base) / 2) + 1, 0, 5).astype(int); assert np.abs(P.mean(0) - np.bincount(j, minlength=6) / len(f)).max() < .02


def test_high_cannot_end_below_what_was_already_reached():
    m = Forecast().fit(frame(4000)); f = frame(5); f["ext"] = f.base + 6; P = m.odds(f); assert (P[:, :4] < .01).all()       # 6 above base lands in the fifth range
    f = frame(5, kind="low"); m2 = Forecast().fit(frame(4000, kind="low")); f["ext"] = f.base; P = m2.odds(f); assert (P[:, 2:] < .01).all()

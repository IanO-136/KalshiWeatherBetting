import numpy as np, pandas as pd
from weather.wx import attach

D = pd.Timestamp("2026-01-10"); T = lambda h, m=0: int((D - pd.Timestamp(0)).total_seconds()) + h * 3600 + m * 60


def run(extra=False):
    fc = pd.DataFrame([dict(runtime=str(D + pd.Timedelta(hours=r)), ftime=str(D + pd.Timedelta(hours=f)), tmp=40., txn=(F if f == 24 else np.nan), xnd=2., city="NY") for r, F in ((-5, 50.), (7, 55.)) for f in range(max(r + 5, 0), 31, 3) if (f - r) % 1 == 0] +
                      [dict(runtime=str(D + pd.Timedelta(hours=r)), ftime=str(D + pd.Timedelta(hours=24)), tmp=40., txn=F, xnd=2., city="NY") for r, F in ((-5, 50.), (7, 55.))]).drop_duplicates(["runtime", "ftime"], keep="last")
    pub = pd.DataFrame(dict(runtime=[D - pd.Timedelta(hours=5), D + pd.Timedelta(hours=7)], pub=pd.to_datetime([D - pd.Timedelta(hours=4), D + pd.Timedelta(hours=8, minutes=15)]).tz_localize("UTC")))
    ob = [("04:51", 60.), ("08:51", 41.), ("14:51", 47.)] + ([("15:51", 99.)] if extra else [])
    obs = pd.DataFrame(dict(valid=[f"2026-01-10 {a}" for a, _ in ob], tmpf=[b for _, b in ob], max_tmpf_6hr=np.nan, min_tmpf_6hr=np.nan, city="NY"))
    d = pd.DataFrame(dict(city="NY", kind="high", day=D, ts=[T(8, 10), T(8, 20), T(9), T(9, 10), T(15), T(15, 10), T(16)]))
    return attach(d, fc, pub, obs).set_index("ts")


def test_forecast_and_readings_only_after_they_are_public():
    r = run()
    assert r.F[T(8, 10)] == 50 and r.F[T(8, 20)] == 55 and r.F1[T(8, 20)] == 50       # came out at 08:15, so we can use it from 08:20
    assert np.isnan(r.ext[T(9)]) and r.ext[T(9, 10)] == 41                               # 04:51 still counts as the day before
    assert r.ext[T(15)] == 41 and r.ext[T(15, 10)] == 47


def test_later_readings_change_nothing_earlier():
    a, b = run(), run(True); pd.testing.assert_frame_equal(a, b)


def test_official_day_runs_midnight_to_midnight():
    """If it's warm just after midnight, that counts towards the high even when the afternoon is forecast to be cooler."""
    fc = pd.DataFrame([dict(runtime=str(D - pd.Timedelta(hours=11)), ftime=str(D + pd.Timedelta(hours=h)), tmp=(60. if h <= 6 else 30.), txn=(45. if h == 24 else np.nan), xnd=2., city="NY") for h in range(-6, 31, 3)])
    pub = pd.DataFrame(dict(runtime=[D - pd.Timedelta(hours=11)], pub=pd.to_datetime([D - pd.Timedelta(hours=10)]).tz_localize("UTC")))
    obs = pd.DataFrame(dict(valid=["2026-01-09 20:51"], tmpf=[60.], max_tmpf_6hr=np.nan, min_tmpf_6hr=np.nan, city="NY"))
    r = attach(pd.DataFrame(dict(city="NY", kind="high", day=D, ts=[T(0), T(12)])), fc, pub, obs).set_index("ts")
    assert r.txn[T(0)] == 45 and r.F[T(0)] == 60 and r.rem[T(0)] == 60 and r.rem[T(12)] == 30

import numpy as np
import pandas as pd

from weather.panel import bounds, carry, dollars, fee, next_volume, runs, set_margins


def test_carry_never_looks_ahead():
    x = carry(np.array([120, 300]), np.array([.4, .6]), np.array([60, 120, 180, 240, 300, 360]), 0.0)
    assert x.tolist() == [0, .4, .4, .4, .6, .6]


def test_set_margins():
    b = np.array([[.5, .6], [.5, .5]]); a = np.array([[.55, .65], [.4, .5]])
    s, y = set_margins(b, a)
    assert np.isclose(s[0], .1 - fee(.5) - fee(.6)) and s[1] < 0
    assert y[0] < 0 and np.isclose(y[1], .1 - fee(.4) - fee(.5))
    assert set_margins(np.array([[0., .2]]), np.array([[1., .3]]))[1][0] == -np.inf


def test_runs_volume_bounds_dollars():
    assert runs([0, 1, 1, 0, 1]) == [(1, 2), (4, 1)]
    assert next_volume(np.arange(10.)[:, None], 2, 3)[0] == 3 + 4 + 5
    M = lambda **k: type("M", (), k)
    assert bounds(M(strike_type="greater", floor_strike=74.99)) == (75, np.inf)
    assert bounds(M(strike_type="greater", floor_strike=74)) == (75, np.inf)
    assert bounds(M(strike_type="less", cap_strike=67)) == (-np.inf, 66)
    d = pd.DataFrame(dict(t=[1, 2], day=[1, 1], p=[.1, .1], c=[.5, .5], s=[150, 150]))
    assert np.isclose(dollars(d, "p", "c", "s"), 20)       # $100 gets you 200 of them at 50c

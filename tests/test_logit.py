import numpy as np, pandas as pd
from weather.logit import fit, softmax, trades


def test_recovers_known_tilt_and_leaves_fair_odds_alone():
    r = np.random.default_rng(1); M = r.dirichlet(np.ones(6) * 2, 6000); z = np.tile(np.arange(6) - 2.5, (6000, 1)) * r.normal(size=(6000, 1))
    X = np.stack([np.log(M), z], -1)
    for true in (0.0, .3):
        P = softmax(X @ np.array([1., true])); win = (P.cumsum(1) > r.random((6000, 1))).argmax(1)
        assert np.allclose(fit(X, win, np.array([1., 1.]), np.array([1., 0.])), [1, true], atol=.05)


def test_trade_uses_next_minute_price_and_payout():
    d = dict(series="s", event="e", day=1, hrs=0, kind="high", city="NY", win=2)
    for j in range(6): d |= {f"bid_{j}": .1, f"ask_{j}": .2, f"bid1_{j}": .12, f"ask1_{j}": .25}
    Q = np.full((1, 6), .1); Q[0, 2] = .5
    t = trades(pd.DataFrame([d]), Q, .02).iloc[0]
    assert t.yes and t.j == 2 and np.isclose(t.net, 1 - .25 - .07 * .25 * .75)

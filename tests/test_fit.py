import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1] / "research"))
from scipy_free import fit, probs

SHAPE = np.array([-np.inf, 0, 2, 4, 6, 8])


def test_recovers_a_known_curve_and_ignores_the_odd_range():
    p = probs(3.0, 2.2, SHAPE)
    assert np.isclose(p.sum(), 1) and np.allclose(fit(p[None], SHAPE)[0], p)
    bad = p.copy(); bad[2] += .15                       # make one range stick out
    assert np.allclose(fit(bad[None], SHAPE, leave=2)[0], p)
    assert fit(p[None], SHAPE, shift=np.array([2.0]))[0][4] > p[4]

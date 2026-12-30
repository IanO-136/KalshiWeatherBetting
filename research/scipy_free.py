"""Fits a bell curve to the range prices by trying lots of centres and widths. Saves us installing SciPy."""
from math import erf, sqrt
import numpy as np
MU = np.arange(-9, 18.01, .25); SD = np.array([.4, .6, .8, 1, 1.25, 1.5, 1.8, 2.2, 2.7, 3.3, 4, 5, 6.5])
GRID = np.array([(m, s) for m in MU for s in SD])
_cache = {}


def probs(mu, sd, shape):
    """The chance of landing in each range. shape is where each range starts, counted from the second one.
    The first has no bottom, so it's -inf."""
    edges = np.concatenate([[-np.inf], np.asarray(shape[1:], float) - .5, [np.inf]])
    c = np.array([0.0 if e == -np.inf else 1.0 if e == np.inf else .5 * (1 + erf((e - mu) / sd / sqrt(2))) for e in edges])
    return np.diff(c)


def table(shape):
    k = tuple(shape)
    if k not in _cache:
        assert shape[0] == -np.inf and np.all(np.diff(shape[1:]) > 0)
        _cache[k] = np.array([probs(m, s, shape) for m, s in GRID])
    return _cache[k]


def fit(p, shape, leave=None, shift=None):
    """The fitted chances for each row of p. You can leave one range out, or shift the centre."""
    Q = table(shape); keep = np.arange(Q.shape[1]) != (-1 if leave is None else leave)
    best = np.empty(len(p), int)
    for a in range(0, len(p), 5000):
        x = p[a:a + 5000][:, keep]
        best[a:a + 5000] = np.argmin((Q[:, keep] ** 2).sum(1) - 2 * x @ Q[:, keep].T, axis=1)
    if shift is None:
        return Q[best]
    return np.array([probs(GRID[b][0] + s, GRID[b][1], shape) for b, s in zip(best, shift)])

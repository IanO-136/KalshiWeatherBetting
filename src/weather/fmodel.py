"""Turns a forecast and the latest readings into odds for the six ranges, then mixes in the market's own odds."""
import numpy as np
from math import erf, sqrt
from .logit import fit as clfit, softmax
CITY = ["NY", "PHIL", "AUS", "MIA", "LAX", "CHI", "DEN", "DAL", "HOU"]
Phi = np.vectorize(lambda z: .5 * (1 + erf(z / sqrt(2))))
EDGE = np.array([-.5, 1.5, 3.5, 5.5, 7.5])                      # where the ranges meet, measured from `base`


def bucket(f): return f.kind.astype(str) + "_" + np.clip(np.floor(f.hrs / 3), -3, 8).astype(int).astype(str)


def xmat(f):
    s = np.where(f.kind == "high", 1, -1); r = f.resid.fillna(0).clip(-8, 8).to_numpy(); rev = (f.txn - f.F1).fillna(0).clip(-4, 4).to_numpy()
    e = s * (f.ext - f.F).fillna(-30).to_numpy(); q = s * (f.rem - f.F).fillna(-30).to_numpy(); hope = np.maximum(e, q + s * r); hope = np.where(hope < -20, 0, hope).clip(-10, 10) * s
    over = np.clip(np.nan_to_num(s * (f.ext - f.F).to_numpy(), nan=-10), -10, 5); near = np.maximum(over + 3, 0) * s
    return np.column_stack([np.ones(len(f)), r, rev, near, hope] + [(f.city == c).to_numpy(float) for c in CITY])


class Forecast:
    def fit(self, f):
        self.m = {}; b = bucket(f)
        for k in b.unique():
            g = f[(b == k) & f.temp.notna()]; X = xmat(g); y = (g.temp - g.F).to_numpy(); L = np.diag([1e-3, 5, 20, 5, 5] + [15] * len(CITY)); w = np.linalg.solve(X.T @ X + L, X.T @ y)
            e2 = np.minimum((y - X @ w) ** 2, 100); V = np.column_stack([np.ones(len(g)), g.X.clip(.5, 8) ** 2]); a, *_ = np.linalg.lstsq(V, e2, rcond=None)
            a = np.array([e2.mean(), 0]) if a[1] <= 0 else np.array([0, e2.mean() / V[:, 1].mean()]) if a[0] < 0 else a; self.m[k] = (w, a)
        return self

    def mean_sd(self, f):
        b = bucket(f).to_numpy(); mu, sd = np.full(len(f), np.nan), np.full(len(f), np.nan); X = xmat(f)
        for k, (w, a) in self.m.items():
            i = b == k; mu[i] = f.F.to_numpy()[i] + X[i] @ w; sd[i] = np.sqrt(np.maximum(a[0] + a[1] * f.X.clip(.5, 8).to_numpy()[i] ** 2, .3))
        return mu, sd

    def odds(self, f, eps=.012):
        """The high can't end up below the highest reading so far, and the low can't end up above the lowest."""
        mu, sd = self.mean_sd(f); e = f.base.to_numpy()[:, None] + EDGE; F = Phi((e - mu[:, None]) / sd[:, None]); x = np.round(f.ext.to_numpy())[:, None]
        hi = (f.kind == "high").to_numpy()[:, None]; has = ~np.isnan(x)
        F = np.where(has & hi & (e < x), 0, F); F = np.where(has & ~hi & (e > x), 1, F)
        P = np.diff(np.column_stack([np.zeros(len(f)), F, np.ones(len(f))]), axis=1); return (1 - eps) * P + eps / 6


def market(f):
    B, A = (f[[f"{k}_{j}" for j in range(6)]].to_numpy() for k in ("bid", "ask")); M = np.clip((A + B) / 2, .004, .996); return M / M.sum(1, keepdims=True)


class Blend:
    """use='both' mixes market and forecast, use='sharp' looks at the market only."""
    def __init__(self, use="both"): self.use = use

    def X(self, f, P):
        M = market(f); end = np.tile(np.array([1., 0, 0, 0, 0, 1]), (len(f), 1)); return np.stack([np.log(M), end] + ([np.log(P)] if self.use == "both" else []), -1)

    def fit(self, f):
        self.fc = Forecast().fit(f); X = self.X(f, self.fc.odds(f)); b = self.grp(f); K = X.shape[2]; self.w = {}
        w0 = clfit(X, f.win.to_numpy(), np.r_[5., np.full(K - 1, 20.)], np.r_[1., np.zeros(K - 1)])
        for k in np.unique(b): i = b == k; self.w[k] = clfit(X[i], f.win.to_numpy()[i], np.full(K, 60.), w0)
        return self

    def grp(self, f): return np.where(f.hrs < 6, "eve", np.where(f.hrs < 14, "night", "day")).astype(object) + f.kind.astype(str).to_numpy()

    def predict(self, f):
        X = self.X(f, self.fc.odds(f)); b = self.grp(f); Q = np.zeros(X.shape[:2])
        for k in np.unique(b): Q[b == k] = softmax(X[b == k] @ self.w[k])
        return Q

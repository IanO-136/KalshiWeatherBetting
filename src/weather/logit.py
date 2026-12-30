"""Starts from the market's odds and nudges them using our signals (a conditional logit).
Exactly one of the six ranges wins."""
import numpy as np


def softmax(U):
    U = U - U.max(1, keepdims=True); E = np.exp(U); return E / E.sum(1, keepdims=True)


def fit(X, win, l2, prior, it=30):
    """X is [event, range, feature]. Weights get pulled back towards `prior`, which means trusting the market as is."""
    w = prior.astype(float).copy(); n = np.arange(len(X))
    for _ in range(it):
        P = softmax(X @ w); m = (P[..., None] * X).sum(1)
        g = (X[n, win] - m).sum(0) - l2 * (w - prior)
        H = np.einsum("nj,njk,njl->kl", P, X, X) - m.T @ m + np.diag(l2)
        s = np.linalg.solve(H, g); w += np.clip(s, -1, 1)
        if np.abs(s).max() < 1e-6: break
    return w


def design(f, sig, anchor=True):
    """Columns: log of the market odds, each signal times distance from the middle, anchoring, and a flag for the end ranges."""
    B, A = (f[[f"{k}_{j}" for j in range(6)]].to_numpy() for k in ("bid", "ask"))
    M = np.clip((A + B) / 2, .004, .996); M = M / M.sum(1, keepdims=True)
    c = f.base.to_numpy()[:, None] + np.array([-1.5, .5, 2.5, 4.5, 6.5, 8.5])
    z = np.clip((c - f["mean"].to_numpy()[:, None]) / np.maximum(f.wid.to_numpy(), .8)[:, None], -4, 4)
    X = [np.log(M)]
    for s in sig:
        x = np.clip(np.nan_to_num(f[s].to_numpy()) / np.maximum(f.wid.to_numpy(), .8), -3, 3)
        X.append(z * x[:, None])
    if anchor:
        y = f.ylast.to_numpy()[:, None]
        X += [np.nan_to_num((np.abs(c - y) <= 1).astype(float)), np.tile(np.array([1., 0, 0, 0, 0, 1]), (len(f), 1))]
    return np.stack(X, -1), M


def oos(f, sig, l2=20., anchor=True, folds=6, embargo=1):
    """Predict each block of days with a model that only saw the other blocks."""
    X, _ = design(f, sig, anchor); pr = np.r_[1., np.zeros(X.shape[2] - 1)]; L = np.r_[5., np.full(X.shape[2] - 1, l2)]
    days = np.sort(f.day.unique()); Q = np.full((len(f), 6), np.nan); W = []
    for b in np.array_split(days, folds):
        te = f.day.isin(b).to_numpy(); e = np.timedelta64(embargo, "D")
        tr = ((f.day < b[0] - e) | (f.day > b[-1] + e)).to_numpy()
        w = fit(X[tr], f.win.to_numpy()[tr], L, pr); W.append(w); Q[te] = softmax(X[te] @ w)
    return Q, np.array(W)


def trades(f, Q, margin):
    """The best bet for each event and time, if its edge after fees is at least `margin`. We buy one minute later."""
    g = lambda k: f[[f"{k}_{j}" for j in range(6)]].to_numpy()
    fee = lambda p: .07 * p * (1 - p)
    B, A, B1, A1 = g("bid"), g("ask"), g("bid1"), g("ask1")
    E = np.concatenate([np.where((A < 1) & (A > 0), Q - A - fee(A), -9), np.where(B > 0, B - Q - fee(B), -9)], 1)
    j = E.argmax(1); r = np.arange(len(f)); yes = j < 6; k = j % 6
    p = np.where(yes, A1[r, k], 1 - B1[r, k]); won = np.where(yes, f.win.to_numpy() == k, f.win.to_numpy() != k)
    t = f[["series", "event", "day", "hrs", "kind", "city"]].copy()
    t["yes"], t["j"], t["edge"], t["p"], t["net"] = yes, k, E[r, j], p, won - p - fee(p)
    return t[(t.edge >= margin) & (p > 0) & (p < 1)]

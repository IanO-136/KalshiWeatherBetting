"""How much should we sharpen the market's odds, and can other cities tell us when? Always scored on days
the model didn't see. At most one bet per event, at the first hour we check where the edge is big enough."""
import sys; sys.path.insert(0, "src")
import numpy as np, pandas as pd
from weather.logit import design, fit, softmax, trades
from weather.panel import day_range
pd.set_option("display.width", 230)
HRS = [0, 6, 12, 15, 18]


def load(path="data/r2/feat_flow.parquet"):
    f = pd.read_parquet(path); f = f[f.hrs.isin(HRS) & (f.spread <= .6) & f["mean"].notna()].sort_values(["ts", "event"]).reset_index(drop=True)
    f["calm"] = -np.abs(f.yerr.fillna(0)) / f.wid
    k = f.assign(v=np.abs(f.yerr.fillna(0)) / f.wid).groupby(["day", "hrs"]).v
    f["net_calm"] = -((k.transform("sum") - np.abs(f.yerr.fillna(0)) / f.wid) / (k.transform("size") - 1).clip(lower=1))
    f["calm_fear"] = -f.fear.fillna(0).clip(-1, 1); f["late"] = (f.hrs - 10) / 8; f["is_low"] = (f.kind == "low").astype(float); return f


MODS = {"one sharpness": [], "by hour": ["late"], "fear (cross-city)": ["calm_fear"], "yesterday calm, own": ["calm"], "yesterday calm, network": ["net_calm"],
        "all certainty": ["late", "calm_fear", "calm", "net_calm", "is_low"]}
MODS_DIR = {"flow own": (["flow"], []), "flow network": (["all_flow"], []), "fear + gap": (["gap"], ["calm_fear"])}


def make(f, mods, dirs=()):
    X, M = design(f, list(dirs), False); L = np.log(M)
    end = np.tile(np.array([1., 0, 0, 0, 0, 1]), (len(f), 1))
    return np.concatenate([X, end[..., None]] + [(L * (f[m].to_numpy() - 0)[:, None])[..., None] for m in mods], -1), M


def train(X, win):
    K = X.shape[2]; return fit(X, win, np.r_[5., np.full(K - 1, 20.)], np.r_[1., np.zeros(K - 1)])


def folds(f, n=6):
    for b in np.array_split(np.sort(f.day.unique()), n):
        e = np.timedelta64(1, "D"); yield ((f.day < b[0] - e) | (f.day > b[-1] + e)).to_numpy(), f.day.isin(b).to_numpy()


def report(name, f, Q, M):
    r = np.arange(len(f)); f = f.assign(g=np.log(Q[r, f.win]) - np.log(M[r, f.win])); v = day_range(f, "g"); o = []
    for m in (.02, .05, .08):
        t = trades(f, Q, m); t["ts"] = f.loc[t.index, "ts"]; t = t.sort_values("ts").drop_duplicates("event"); n = day_range(t, "net") if len(t) else (np.nan,) * 3
        mo = t.groupby(t.day.dt.month).net.mean() * 100
        o.append(dict(model=name, gain=1000 * v[0], g_lo=1000 * v[1], g_hi=1000 * v[2], margin=m, bets=len(t), days=t.day.nunique(), net_c=100 * n[0], lo=100 * n[1], hi=100 * n[2],
                      ret=100 * t.net.sum() / max(t.p.sum(), .01), price=t.p.mean(), yes=t.yes.mean(), **{f"m{k}": x for k, x in mo.items()}))
    return o


if __name__ == "__main__":
    f = load(); O = []
    for name, (d, m) in {**{k: ([], v) for k, v in MODS.items()}, **MODS_DIR}.items():
        X, M = make(f, m, d); Q = np.zeros_like(M)
        for tr, te in folds(f): Q[te] = softmax(X[te] @ train(X[tr], f.win.to_numpy()[tr]))
        O += report(name, f, Q, M); print(name, "coefficients", np.round(train(X, f.win.to_numpy()), 2))
    from sklearn.ensemble import HistGradientBoostingClassifier as H
    _, M = make(f, []); S = ["mv3", "mv12", "yerr", "gap", "fear", "flow", "all_flow", "wid", "hrs", "near_mv12", "all_mv12", "west_mv12", "other_mv12", "all_yerr", "calm", "net_calm"]
    c = f.base.to_numpy()[:, None] + np.array([-1.5, .5, 2.5, 4.5, 6.5, 8.5]); z = (c - f["mean"].to_numpy()[:, None]) / f.wid.to_numpy()[:, None]; F = f[S].to_numpy(float)
    Z = np.concatenate([np.column_stack([np.log(M[:, j] / (1 - M[:, j])), z[:, j], np.full(len(f), j in (0, 5)), np.sort(M, 1)[:, -1], F]) for j in range(6)]); y = np.concatenate([f.win == j for j in range(6)])
    P = np.zeros(len(y))
    for tr, te in folds(f): P[np.tile(te, 6)] = H(max_iter=80, learning_rate=.04, max_leaf_nodes=8, min_samples_leaf=300, l2_regularization=20, early_stopping=False, random_state=0).fit(Z[np.tile(tr, 6)], y[np.tile(tr, 6)]).predict_proba(Z[np.tile(te, 6)])[:, 1]
    Q = P.reshape(6, -1).T; O += report("machine learning", f, Q / Q.sum(1, keepdims=True), M)
    print("events", f.event.nunique(), "days", f.day.nunique()); print(pd.DataFrame(O).round(1).to_string())

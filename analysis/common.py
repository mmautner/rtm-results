"""Shared loading and helpers for the analysis scripts. Reads analysis/precincts.csv."""
import csv, math, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def f(x):
    return float(x) if x not in ("", None) else np.nan


def load():
    """Precincts with at least 100 RTM votes and Census values. Derived fields:
    n = RTM votes (yes + no), y = yes %, dem = Becerra % of the Becerra + Hilton vote (NaN where the county suppressed it for privacy),
    tr = % of workers commuting by transit, linc = log median household income, ba = % with a bachelor's degree,
    zc = % of households with no car, lrail = log miles to the nearest BART or Caltrain station."""
    R = list(csv.DictReader(open(os.path.join(HERE, "precincts.csv"))))
    for r in R:
        for k in ("yes", "no", "gov_d", "gov_r", "pop", "density", "income", "transit_share", "walk_share",
                  "wfh_share", "zerocar", "ba_plus", "rail_mi", "reg", "ballots"):
            r[k] = f(r[k])
        r["n"] = r["yes"] + r["no"]; r["y"] = 100 * r["yes"] / r["n"]
        r["dem"] = 100 * r["gov_d"] / (r["gov_d"] + r["gov_r"]) if r["gov_d"] + r["gov_r"] > 0 else np.nan
        r["linc"] = math.log(r["income"]) if r["income"] == r["income"] and r["income"] > 0 else np.nan
        r["ldens"] = math.log(max(r["density"], 100)) if r["density"] == r["density"] else np.nan
        r["tr"] = 100 * r["transit_share"]; r["zc"] = 100 * r["zerocar"]; r["ba"] = 100 * r["ba_plus"]
        r["lrail"] = math.log(max(r["rail_mi"], 0.1))
    return [r for r in R if r["n"] >= 100 and not np.isnan(r["linc"]) and not np.isnan(r["tr"])]


def votes(rs):
    return sum(r["n"] for r in rs)


def tot(rs):
    """Yes % of the group's combined RTM votes."""
    return 100 * sum(r["yes"] for r in rs) / votes(rs)


def net(rs):
    """Net yes votes (yes minus no)."""
    return sum(r["yes"] - r["no"] for r in rs)


def becerra(rs):
    """Becerra % of the group's combined Becerra + Hilton vote."""
    return 100 * sum(r["gov_d"] for r in rs) / sum(r["gov_d"] + r["gov_r"] for r in rs)


def qcut(rs, k, nq):
    """Assign r[k + "_q"] in 0..nq-1: groups of (nearly) equal RTM votes, sorted by k."""
    v = sorted(rs, key=lambda r: r[k]); cum = np.cumsum([r["n"] for r in v]); T = cum[-1]
    for r, cm in zip(v, cum):
        r[k + "_q"] = min(int(nq * (cm - r["n"] / 2) / T), nq - 1)


def wavg(rs, k):
    return np.average([r[k] for r in rs], weights=[r["n"] for r in rs])


def wls(rs, xs, fe=False, show=True, label=""):
    """Regress yes % on predictors, weighted by RTM votes. Predictors are standardized (weighted SD), so each
    coefficient is points of yes % per 1 SD. fe adds county fixed effects. HC1 robust standard errors.
    Returns (coefficients, R², rows used, residuals)."""
    rs = [r for r in rs if all(not np.isnan(r[x]) for x in xs)]
    w = np.array([r["n"] for r in rs]); y = np.array([r["y"] for r in rs])
    X = [np.array([r[x] for r in rs]) for x in xs]
    sds = [math.sqrt(np.average((x - np.average(x, weights=w))**2, weights=w)) for x in X]
    cols = [np.ones(len(rs))] + [x / s for x, s in zip(X, sds)]
    if fe:
        cs = sorted(set(r["county"] for r in rs))
        for c in cs[1:]:
            cols.append(np.array([1.0 if r["county"] == c else 0 for r in rs]))
    A = np.column_stack(cols); sw = np.sqrt(w)
    b, *_ = np.linalg.lstsq(A * sw[:, None], y * sw, rcond=None)
    e = y - A @ b
    r2 = 1 - np.sum(w * e**2) / np.sum(w * (y - np.average(y, weights=w))**2)
    Aw = A * sw[:, None]; ew = e * sw
    XtXi = np.linalg.inv(Aw.T @ Aw); meat = (Aw * ew[:, None]).T @ (Aw * ew[:, None])
    se = np.sqrt(np.diag(XtXi @ meat @ XtXi) * len(rs) / (len(rs) - A.shape[1]))
    if show:
        s = ", ".join(f"{x} {b[i+1]:+.2f} (se {se[i+1]:.2f})" for i, x in enumerate(xs))
        print(f"  {label:38s} n={len(rs):4d} R2={r2:.3f}{' +countyFE' if fe else ''} | {s}")
    return b, r2, rs, e

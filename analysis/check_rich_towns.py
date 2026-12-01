"""Claim (dropped from the email): rich towns on rail voted yes; towns with a station but little use did worse.

Residuals are each precinct's yes % minus the prediction from income, transit commute share and county
(res), and also Becerra share (res+Gov). City figures are vote-weighted precinct averages.

    pipeline/.venv/bin/python -I analysis/check_rich_towns.py
"""
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from common import load, votes, tot, wls, wavg

R = load()
_, _, rs, e = wls(R, ["linc", "tr"], fe=True, show=False)
for r, x in zip(rs, e): r["res"] = x
G = [r for r in R if r["dem"] == r["dem"]]
_, _, rs, e = wls(G, ["linc", "tr", "dem"], fe=True, show=False)
for r, x in zip(rs, e): r["res2"] = x

cities = collections.defaultdict(list)
for r in R: cities[(r["city"] or "(unincorporated)", r["county"])].append(r)


def row(k, v):
    d = wavg(v, "res2") if all(r["dem"] == r["dem"] for r in v) else float("nan")
    st = collections.Counter(f"{r['rail_name']} {r['rail_net']}" for r in v).most_common(1)[0][0]
    return (f" {k[0]:18s} {k[1][:12]:12s} votes {votes(v):6.0f} yes {tot(v):5.1f} income ${wavg(v, 'income') / 1e3:4.0f}k"
            f" transit {wavg(v, 'tr'):4.1f}% rail {wavg(v, 'rail_mi'):4.1f} mi ({st}) res {wavg(v, 'res'):+5.1f} res+Gov {d:+5.1f}")


named = ["Piedmont", "Orinda", "Menlo Park", "Mountain View", "Pleasanton", "Dublin", "Livermore", "Millbrae"]
print("== NAMED TOWNS")
for k, v in cities.items():
    if k[0] in named: print(row(k, v))

rich = sorted([(k, v) for k, v in cities.items() if votes(v) >= 3000 and wavg(v, "income") >= 175000],
              key=lambda kv: -wavg(kv[1], "res"))
print("\n== ALL CITIES WITH 3,000+ VOTES AND MEDIAN INCOME $175k+, BY RESIDUAL")
for k, v in rich: print(row(k, v))

print("\n== THOSE CITIES: mean residual by distance to rail")
for lo, hi in ((0, 1), (1, 2), (2, 4), (4, 99)):
    s = [v for k, v in rich if lo <= wavg(v, "rail_mi") < hi]
    if s: print(f" {lo}-{hi} mi: {len(s)} cities, mean residual {np.mean([wavg(v, 'res') for v in s]):+.1f}")

print("\n== PRECINCT MODELS: does distance to rail add beyond transit commuting (and partisanship)?")
for xs in (["linc", "tr"], ["linc", "tr", "lrail"]):
    wls(R, xs, fe=True, label="+".join(xs))
for xs in (["linc", "tr", "dem"], ["linc", "tr", "dem", "lrail"]):
    wls(G, xs, fe=True, label="+".join(xs) + " (with Governor)")

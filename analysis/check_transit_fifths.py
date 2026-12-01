"""Claim: the most transit-oriented precincts gave RTM most of its margin.

Splits precincts into five groups of equal RTM votes by share of workers commuting by transit, three ways:
all five counties together, without San Francisco, and within each county (fifths cut separately per county,
then pooled). Prints each fifth's yes %, net yes votes and county mix.

    pipeline/.venv/bin/python -I analysis/check_transit_fifths.py
"""
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load, votes, tot, net, qcut

R = load()
COUNTIES = sorted(set(r["county"] for r in R))


def mix(q):
    m = collections.Counter()
    for r in q: m[r["county"]] += r["n"]
    return ", ".join(f"{c} {100 * v / votes(q):.0f}%" for c, v in m.most_common() if v / votes(q) >= 0.005)


def fifths(rs, label):
    qcut(rs, "tr", 5)
    print(f"\n== {label}: {len(rs)} precincts, {votes(rs):,.0f} votes, net {net(rs):+,.0f}")
    for j in range(5):
        q = [r for r in rs if r["tr_q"] == j]
        print(f" fifth {j+1}  transit {min(r['tr'] for r in q):4.1f}-{max(r['tr'] for r in q):4.1f}%  votes {votes(q):8,.0f}"
              f"  yes {tot(q):.1f}%  net {net(q):+9,.0f} | {mix(q)}")


fifths(list(R), "ALL FIVE COUNTIES")
fifths([r for r in R if r["county"] != "San Francisco"], "WITHOUT SAN FRANCISCO")

pooled = collections.defaultdict(list)
print("\n== WITHIN EACH COUNTY: yes % by that county's own transit fifths")
for c in COUNTIES:
    rs = [r for r in R if r["county"] == c]; qcut(rs, "tr", 5)
    for r in rs: pooled[r["tr_q"]].append(r)
    print(f" {c:14s} " + "  ".join(f"{j+1}: {tot([r for r in rs if r['tr_q'] == j]):.1f}" for j in range(5)))
print("\n== WITHIN-COUNTY FIFTHS, POOLED")
for j in range(5):
    q = pooled[j]
    print(f" fifth {j+1}  votes {votes(q):8,.0f}  yes {tot(q):.1f}%  net {net(q):+9,.0f}")

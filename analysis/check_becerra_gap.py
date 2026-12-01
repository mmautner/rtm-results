"""Claim: RTM ran behind Becerra almost everywhere, and by less where people commute by transit.

Covers all five counties (Alameda from its certified Statement of Vote; 43 small Alameda precincts are
suppressed there for voter privacy and left out). The gap is Becerra's share of
the Becerra + Hilton vote minus RTM's yes share. The "minimum defectors" figure is a floor on Becerra voters who
did not vote yes: it assumes every Hilton voter voted no, so yes votes beyond Hilton's share must be Becerra
voters, and the shortfall from Becerra's share must be Becerra voters who voted no or skipped RTM.

    pipeline/.venv/bin/python -I analysis/check_becerra_gap.py
"""
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load, votes, tot, becerra, qcut

G = [r for r in load() if r["dem"] == r["dem"]]
gap = lambda rs: becerra(rs) - tot(rs)
floor = lambda rs: sum(max(r["dem"] - r["y"], 0) / 100 * r["n"] for r in rs)
bec_voters = lambda rs: sum(r["dem"] / 100 * r["n"] for r in rs)


def mix(q):
    m = collections.Counter()
    for r in q: m[r["county"]] += r["n"]
    return ", ".join(f"{c} {100 * v / votes(q):.0f}%" for c, v in m.most_common() if v / votes(q) >= 0.005)


print(f"{len(G)} precincts, {votes(G):,.0f} RTM votes, counties: {', '.join(sorted(set(r['county'] for r in G)))}")
behind = [r for r in G if r["dem"] > r["y"]]
print(f"RTM behind Becerra in {len(behind)} of {len(G)} precincts, {100 * votes(behind) / votes(G):.1f}% of RTM votes")
print(f"RTM votes / Governor two-candidate votes: {votes(G) / sum(r['gov_d'] + r['gov_r'] for r in G):.3f}")
print(f"Minimum Becerra voters who did not vote yes: {floor(G):,.0f} ({100 * floor(G) / bec_voters(G):.0f}% of Becerra voters, scaled to RTM votes)")


def thirds(rs, label):
    qcut(rs, "tr", 3)
    print(f"\n== {label}: thirds of equal RTM votes by transit commute share")
    for j in range(3):
        q = [r for r in rs if r["tr_q"] == j]
        print(f" third {j+1}  transit {min(r['tr'] for r in q):.1f}-{max(r['tr'] for r in q):.1f}%  votes {votes(q):,.0f}"
              f"  Becerra {becerra(q):.1f}  RTM {tot(q):.1f}  gap {gap(q):.1f}"
              f"  | min defectors {floor(q):,.0f} ({100 * floor(q) / bec_voters(q):.0f}%) | {mix(q)}")


thirds(list(G), "FIVE COUNTIES")
thirds([r for r in G if r["county"] != "San Francisco"], "WITHOUT SAN FRANCISCO")

print("\n== WITHIN EACH COUNTY: gap (Becerra share) by that county's own transit thirds")
for c in sorted(set(r["county"] for r in G)):
    rs = [r for r in G if r["county"] == c]; qcut(rs, "tr", 3)
    print(f" {c:14s} " + "  ".join(
        f"{j+1}: {gap([r for r in rs if r['tr_q'] == j]):5.1f} ({becerra([r for r in rs if r['tr_q'] == j]):.0f})" for j in range(3)))

print("\n== GAP BY TRANSIT THIRD, WITHIN BANDS OF BECERRA SHARE (without SF)")
H = [r for r in G if r["county"] != "San Francisco"]
for lo, hi in ((0, 55), (55, 65), (65, 75), (75, 101)):
    b = [r for r in H if lo <= r["dem"] < hi]
    if len(b) < 30: continue
    qcut(b, "tr", 3)
    print(f" Becerra {lo}-{hi}%: {len(b)} precincts  " + "  ".join(f"{j+1}: {gap([r for r in b if r['tr_q'] == j]):.1f}" for j in range(3)))

print("\n== GAP BY BECERRA SHARE (five counties)")
for lo, hi in ((0, 55), (55, 65), (65, 75), (75, 85), (85, 101)):
    b = [r for r in G if lo <= r["dem"] < hi]
    print(f" Becerra {lo}-{hi}%: votes {votes(b):,.0f}  gap {gap(b):.1f}")

"""The full exploratory run behind findings.md: regressions, county breakdowns, partisanship, outliers,
where the margin came from, turnout. Prints everything to stdout.

    pipeline/.venv/bin/python -I analysis/explore.py
"""
import sys, os, math, collections, warnings
warnings.filterwarnings("ignore", "Mean of empty slice")  # precincts with suppressed Governor results
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from common import load, tot, qcut, wls

R = load()
COUNTIES = sorted(set(r["county"] for r in R))
print(f"N precincts {len(R)}, votes {sum(r['n'] for r in R):.0f}, yes {tot(R):.1f}%")
print("\nSTEP 2: yes% on standardized predictors, WLS by votes cast on RTM (pts per 1 SD)")
for xs in (["linc"], ["tr"], ["linc", "tr"], ["zc"], ["linc", "zc"], ["lrail"], ["linc", "lrail"], ["ldens"], ["linc", "tr", "ba"], ["ba"]):
    wls(R, xs, label="+".join(xs))
print(" same with county fixed effects:")
for xs in (["linc"], ["tr"], ["linc", "tr"], ["linc", "zc"], ["linc", "lrail"], ["linc", "tr", "ba"]):
    wls(R, xs, fe=True, label="+".join(xs))
# SDs for interpretation
w = np.array([r["n"] for r in R])
for x in ("linc", "tr", "zc", "ba", "dem", "lrail"):
    v = np.array([r[x] for r in R]); m = ~np.isnan(v)
    print(f"  wSD {x}: {math.sqrt(np.average((v[m]-np.average(v[m],weights=w[m]))**2, weights=w[m])):.3f}  mean {np.average(v[m],weights=w[m]):.2f}")

print("\nWITHIN EACH COUNTY")
for c in COUNTIES:
    rs = [r for r in R if r["county"] == c]
    print(f" {c}: {len(rs)} precincts, yes {tot(rs):.1f}%")
    for xs in (["linc"], ["tr"], ["linc", "tr"], ["linc", "lrail"], ["linc", "tr", "ba"]):
        wls(rs, xs, label="+".join(xs))
    if not all(np.isnan(r["dem"]) for r in rs):
        wls(rs, ["dem"], label="dem"); wls(rs, ["linc", "tr", "dem"], label="linc+tr+dem"); wls(rs, ["linc", "tr", "ba", "dem"], label="linc+tr+ba+dem")

print("\nPARTISANSHIP (precincts with Governor results)")
Rg = [r for r in R if not np.isnan(r["dem"])]
print(f"  {len(Rg)} precincts, yes {tot(Rg):.1f}%")
for xs in (["dem"], ["tr"], ["linc", "tr"], ["linc", "tr", "dem"], ["linc", "lrail", "dem"], ["linc", "tr", "ba", "dem"], ["linc", "zc", "ba", "dem"]):
    wls(Rg, xs, label="+".join(xs)); wls(Rg, xs, fe=True, label="+".join(xs))
# correlation dem vs tr
v1 = np.array([r["dem"] for r in Rg]); v2 = np.array([r["tr"] for r in Rg]); v3 = np.array([r["linc"] for r in Rg]); v4 = np.array([r["ba"] for r in Rg])
print("  corr dem~tr %.2f, dem~linc %.2f, tr~linc %.2f, ba~linc %.2f, ba~dem %.2f" % (np.corrcoef(v1, v2)[0, 1], np.corrcoef(v1, v3)[0, 1], np.corrcoef(v2, v3)[0, 1], np.corrcoef(v4, v3)[0, 1], np.corrcoef(v4, v1)[0, 1]))
# RTM vs Governor: who ran ahead/behind of D
print("  yes% minus Becerra two-party % by county (vote-weighted):")
for c in COUNTIES:
    rs = [r for r in Rg if r["county"] == c]
    if rs: print(f"   {c:14s} yes {tot(rs):.1f}  Becerra {100*sum(r['gov_d'] for r in rs)/sum(r['gov_d']+r['gov_r'] for r in rs):.1f}")

print("  RTM yes% minus Becerra% (gap), by transit tercile within the five counties:")
qcut(Rg, "tr", 3)
for j in range(3):
    s_ = [r for r in Rg if r["tr_q"] == j]
    yes_ = tot(s_); d_ = 100*sum(r["gov_d"] for r in s_)/sum(r["gov_d"]+r["gov_r"] for r in s_)
    print(f"   tercile {j}: tr {min(r['tr'] for r in s_):.1f}-{max(r['tr'] for r in s_):.1f}%  yes {yes_:.1f}  Becerra {d_:.1f}  gap {yes_-d_:+.1f}  ({len(s_)} pcts)")
for c in COUNTIES:
    rs_=[r for r in Rg if r["county"]==c]; qcut(rs_,"tr",3); out=[]
    for j in range(3):
        s_=[r for r in rs_ if r["tr_q"]==j]; out.append(tot(s_)-100*sum(r["gov_d"] for r in s_)/sum(r["gov_d"]+r["gov_r"] for r in s_))
    print(f"   {c:14s} gap by within-county transit tercile: " + " ".join(f"{g:+.1f}" for g in out))
for r in Rg: r["gap"] = r["y"] - r["dem"]
def wls_gap(rs, xs, fe):
    for r in rs: r["_y"] = r["y"]; r["y"] = r["gap"]
    wls(rs, xs, fe=fe, label="GAP~"+"+".join(xs))
    for r in rs: r["y"] = r["_y"]
wls_gap(Rg, ["tr"], False); wls_gap(Rg, ["linc","tr"], True); wls_gap(Rg, ["linc","lrail"], True)
print("\nGROUPS: income tercile x transit tercile (region-wide, vote-weighted cutpoints)")
qcut(R, "linc", 3); qcut(R, "tr", 3)
lab = ["low", "mid", "high"]
print("            transit: " + "  ".join(f"{l:>16s}" for l in lab))
for i in range(3):
    row = []
    for j in range(3):
        rs = [r for r in R if r["linc_q"] == i and r["tr_q"] == j]
        row.append(f"{tot(rs):5.1f}% ({len(rs):4d})" if rs else "-")
    print(f"  income {lab[i]:5s}  " + "  ".join(f"{s:>16s}" for s in row))
for j in range(3):
    rs = [r for r in R if r["tr_q"] == j]
    print(f"  transit tercile {lab[j]}: transit share {min(r['tr'] for r in rs):.1f}-{max(r['tr'] for r in rs):.1f}%")
for i in range(3):
    rs = [r for r in R if r["linc_q"] == i]
    print(f"  income tercile {lab[i]}: ${min(r['income'] for r in rs):,.0f}-${max(r['income'] for r in rs):,.0f}")

print("\nOUTLIERS: residuals from county FE + linc + tr; also raw quadrants")
b, r2, rs, e = wls(R, ["linc", "tr"], fe=True, show=False)
for r, ee in zip(rs, e): r["res"] = ee
def bycity(sel, key):
    g = collections.defaultdict(list)
    for r in sel: g[(r["county"], r["city"] or "(unincorporated)")].append(r)
    return sorted(g.items(), key=key)
hi_inc_lo_tr = [r for r in R if r["income"] >= 175000 and r["tr"] < 4]
print(f" Income >=$175k and transit commute <4%: {len(hi_inc_lo_tr)} precincts, yes {tot(hi_inc_lo_tr):.1f}%")
for (c, city), rs2 in bycity(hi_inc_lo_tr, lambda kv: -tot(kv[1])):
    if sum(r["n"] for r in rs2) > 1500: print(f"   {city:22s} {c:13s} {len(rs2):3d} pcts {sum(r['n'] for r in rs2):6.0f} votes yes {tot(rs2):.1f}% dem {np.nanmean([r['dem'] for r in rs2]):.0f} tr {np.mean([r['tr'] for r in rs2]):.1f}")
lo_inc_hi_tr = [r for r in R if r["income"] < 100000 and r["tr"] >= 12]
print(f" Income <$100k and transit commute >=12%: {len(lo_inc_hi_tr)} precincts, yes {tot(lo_inc_hi_tr):.1f}%")
for (c, city), rs2 in bycity(lo_inc_hi_tr, lambda kv: tot(kv[1])):
    if sum(r["n"] for r in rs2) > 1500: print(f"   {city:22s} {c:13s} {len(rs2):3d} pcts {sum(r['n'] for r in rs2):6.0f} votes yes {tot(rs2):.1f}% dem {np.nanmean([r['dem'] for r in rs2]):.0f} tr {np.mean([r['tr'] for r in rs2]):.1f}")
print(" Cities by mean residual (>=3000 votes):")
g = bycity(R, lambda kv: 0)
g = [(k, v) for k, v in g if sum(r["n"] for r in v) >= 3000]
g.sort(key=lambda kv: np.average([r["res"] for r in kv[1]], weights=[r["n"] for r in kv[1]]))
for item in g[:10] + g[-10:]:
    (c, city), v = item
    print(f"   {city:22s} {c:13s} resid {np.average([r['res'] for r in v], weights=[r['n'] for r in v]):+5.1f} yes {tot(v):.1f}% inc ${np.average([r['income'] for r in v], weights=[r['n'] for r in v]):,.0f} tr {np.average([r['tr'] for r in v], weights=[r['n'] for r in v]):.1f}% dem {np.nanmean([r['dem'] for r in v]):.0f}")

print("\nWHERE THE MARGIN CAME FROM")
allR = R
net = lambda rs: sum(r["yes"] - r["no"] for r in rs)
print(f" total net yes {net(allR):,.0f} of {sum(r['n'] for r in allR):,.0f} votes")
for c in COUNTIES:
    rs = [r for r in allR if r["county"] == c]; print(f"   {c:14s} net {net(rs):+9,.0f} votes {sum(r['n'] for r in rs):8,.0f} yes {tot(rs):.1f}%")
qcut(R, "tr", 5)
for j in range(5):
    rs = [r for r in R if r["tr_q"] == j]
    print(f"   transit quintile {j+1} ({min(r['tr'] for r in rs):.1f}-{max(r['tr'] for r in rs):.1f}%): net {net(rs):+9,.0f}, yes {tot(rs):.1f}%, {len(rs)} pcts, {sum(r['n'] for r in rs):,.0f} votes")
for lo, hi in ((0, .5), (.5, 1), (1, 2), (2, 4), (4, 99)):
    rs = [r for r in R if lo <= r["rail_mi"] < hi]
    print(f"   rail station {lo}-{hi} mi: net {net(rs):+9,.0f}, yes {tot(rs):.1f}%, {len(rs)} pcts, {sum(r['n'] for r in rs):,.0f} votes")
gc = collections.defaultdict(list)
for r in R: gc[(r["county"], r["city"] or "(uninc.)")].append(r)
gs = sorted(gc.items(), key=lambda kv: net(kv[1]))
print(" biggest net-yes cities:"); [print(f"   {k[1]:22s} {k[0]:13s} {net(v):+8,.0f}  yes {tot(v):.1f}%") for k, v in gs[::-1][:8]]
print(" biggest net-no cities:"); [print(f"   {k[1]:22s} {k[0]:13s} {net(v):+8,.0f}  yes {tot(v):.1f}%") for k, v in gs[:8]]

print("\nTURNOUT (where registration exists)")
for c in ("San Francisco", "San Mateo", "Santa Clara"):
    rs = [r for r in R if r["county"] == c and r["reg"] == r["reg"] and r["reg"] > 0]
    qcut(rs, "tr", 3)
    for j in range(3):
        s = [r for r in rs if r["tr_q"] == j]
        print(f"   {c:14s} transit tercile {lab[j]:4s}: RTM votes / registered {100*sum(r['n'] for r in s)/sum(r['reg'] for r in s):.1f}%, yes {tot(s):.1f}%")
for c in ("San Mateo", "Santa Clara"):
    rs = [r for r in R if r["county"] == c and r["ballots"] == r["ballots"] and r["ballots"] > 0]
    print(f"   {c}: RTM drop-off (ballots cast with no RTM vote) {100*(1-sum(r['n'] for r in rs)/sum(r['ballots'] for r in rs)):.1f}%")


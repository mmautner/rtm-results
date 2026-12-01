"""Join Census ACS tract data, Governor results and nearest rail station onto RTM precincts.

Reads build/region.pkl (from pipeline/run.sh), data/raw/, and the Census files fetch_census.sh puts in
analysis/census/ (or the directory given as the first argument). Writes analysis/precincts.csv.

    pipeline/.venv/bin/python -I analysis/join_covariates.py [census_dir]
"""
import sys, csv, json, re, pickle, collections, math
import shapefile, openpyxl
from shapely.geometry import shape, Point
from shapely import STRtree
from shapely.ops import transform
from pyproj import Transformer

import os
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); RAW = REPO + "/data/raw/"
CEN = sys.argv[1] if len(sys.argv) > 1 else REPO + "/analysis/census"
T = Transformer.from_crs("EPSG:4326", "EPSG:2227", always_xy=True)
proj = lambda g: transform(lambda x, y, z=None: T.transform(x, y), g)

d = pickle.load(open(REPO + "/build/region.pkl", "rb"))
prec, water = d["prec"], d["water"]

# ---------- Governor (D share of two-party) ----------
gov = {}
for x in csv.DictReader(open(RAW + "smc/52_ElectionResults_SF_11-23.csv")):
    if x["Contest_title"] == "Governor":
        k = ("San Mateo", x["Precinct_name"]); gov.setdefault(k, collections.Counter())[x["candidate_name"]] += int(x["total_votes"])
gov = {k: (v["XAVIER BECERRA"], v["STEVE HILTON"]) for k, v in gov.items()}
wb = openpyxl.load_workbook(RAW + "sf/sov_20261123.xlsx", read_only=True)
for ws in wb:
    rows = list(ws.iter_rows(values_only=True))
    if not any(r and r[0] and str(r[0]).strip() == "GOVERNOR" for r in rows[:4]): continue
    cur = None
    for r in rows:
        if not r or r[0] is None: continue
        m = re.match(r"PCT (\d+)", str(r[0]))
        if m: cur = m.group(1); continue
        if r[0] == "Total" and cur: gov[("San Francisco", cur)] = (r[8], r[6]); cur = None
summ = json.load(open(RAW + "cc/cc_summary.json"))
g = next(c for c in summ if c["C"] == "GOVERNOR"); K = g["K"]; di, ri = g["CH"].index("XAVIER BECERRA"), g["CH"].index("STEVE HILTON")
for p in json.load(open(RAW + "cc/cc_ALL.json"))["Contests"]:
    if K in p["C"] and p["A"] != "-1": v = p["V"][p["C"].index(K)]; gov[("Contra Costa", p["A"])] = (v[di], v[ri])
x = open(RAW + "scc/detail.xml", encoding="utf-8-sig").read()
i = re.search(r'<Contest key="\d+" text="Governor"', x).start(); j = x.find("</Contest>", i); c = x[i:j]
sc = collections.defaultdict(collections.Counter)
for ch in re.split(r"(?=<Choice )", c)[1:]:
    lab = re.match(r'<Choice key="\d+" text="([^"]+)"', ch).group(1)
    for name, v in re.findall(r'<Precinct name="([^"]+)" votes="(\d+)"', ch): sc[name][lab] += int(v)
for k, v in sc.items(): gov[("Santa Clara", k)] = (v["Xavier Becerra"], v["Steve Hilton"])
# Alameda: certified Statement of Vote (the results-map feed the site uses has only RTM and one House race).
# One "Total" row per precinct; 43 small precincts show *** (suppressed for voter privacy) and are left blank.
wb = openpyxl.load_workbook(RAW + "ac/sov_certified.xlsx", read_only=True)
for ws in wb:
    head = list(ws.iter_rows(min_row=1, max_row=6, values_only=True))
    if not any(len(r) > 2 and r[2] == "1 Governor" for r in head): continue
    hdr = next(r for r in head if "DEM - XAVIER BECERRA" in r)
    di, ri = hdr.index("DEM - XAVIER BECERRA"), hdr.index("REP - STEVE HILTON")
    for r in ws.iter_rows(min_row=7, values_only=True):
        if len(r) > max(di, ri) and r[1] == "Total" and str(r[0] or "").isdigit() and "***" not in (str(r[di]), str(r[ri])):
            gov[("Alameda", str(r[0]))] = (int(r[di] or 0), int(r[ri] or 0))
    break
# SCC turnout
vt = x[:x.find("</VoterTurnout>")]
scc_t = {a: (int(b), int(cc)) for a, b, cc in re.findall(r'<Precinct name="([^"]+)" totalVoters="(\d+)" ballotsCast="(\d+)"', vt)}

# ---------- ACS tracts ----------
acs = collections.defaultdict(dict)
def load(t, cols):
    f = open(f"{CEN}/acsdt5y2023-{t}.dat")
    hdr = f.readline().rstrip("\n").split("|"); idx = [hdr.index(c) for c in cols]
    for line in f:
        if not line.startswith("1400000US06"): continue
        a = line.rstrip("\n").split("|")
        if a[0][9:14] not in ("06001", "06013", "06075", "06081", "06085"): continue
        for c, ix in zip(cols, idx):
            try: acs[a[0][9:]][c] = float(a[ix])
            except ValueError: acs[a[0][9:]][c] = None
load("b19013", ["B19013_E001"]); load("b01003", ["B01003_E001"])
load("b08301", ["B08301_E001", "B08301_E010", "B08301_E019", "B08301_E021"])
load("b25044", ["B25044_E001", "B25044_E003", "B25044_E010"])
load("b15003", ["B15003_E001", "B15003_E022", "B15003_E023", "B15003_E024", "B15003_E025"])
tr = []
r = shapefile.Reader(f"{CEN}/tracts/cb_2023_06_tract_500k.shp")
for sr in r.iterShapeRecords():
    a = sr.record.as_dict()
    if a["GEOID"] in acs:
        gg = proj(shape(sr.shape.__geo_interface__)).buffer(0).difference(water)
        if not gg.is_empty: tr.append((a["GEOID"], gg))
print("tracts", len(tr), file=sys.stderr)
tree = STRtree([g for _, g in tr])

# ---------- stations ----------
st = [(e["tags"].get("name"), e["tags"]["network"], proj(Point(e["lon"], e["lat"]))) for e in json.load(open(RAW + "transit/stations_osm.json"))["elements"] if e["type"] == "node"]
stree = STRtree([p for *_, p in st])

out = []
for p in prec:
    if p["yes"] + p["no"] == 0: continue
    gg = p["geom"].difference(water)
    land = gg.area
    agg = collections.Counter(); incw = 0; incs = 0
    for jx in tree.query(gg):
        gid, tg = tr[jx]; ia = tg.intersection(gg).area
        if ia <= 0: continue
        w = ia / tg.area; a = acs[gid]
        for k, v in a.items():
            if k != "B19013_E001" and v is not None: agg[k] += w * v
        if a["B19013_E001"] and a["B19013_E001"] > 0:
            incw += w * a["B01003_E001"]; incs += w * a["B01003_E001"] * a["B19013_E001"]
    rp = p["geom"].representative_point()
    nj = stree.nearest(rp); dist_mi = rp.distance(st[nj][2]) / 5280
    gk = gov.get((p["county"], p["id"]))
    reg, bal = p.get("reg"), p.get("ballots")
    sq = land / 5280**2
    out.append(dict(county=p["county"], id=p["id"], city=p["city"] or "", yes=p["yes"], no=p["no"], reg=reg or "", ballots=bal or "",
        gov_d=gk[0] if gk else "", gov_r=gk[1] if gk else "",
        pop=agg["B01003_E001"], sqmi=sq, density=agg["B01003_E001"] / sq if sq else "",
        income=incs / incw if incw else "",
        transit_share=agg["B08301_E010"] / agg["B08301_E001"] if agg["B08301_E001"] else "",
        walk_share=agg["B08301_E019"] / agg["B08301_E001"] if agg["B08301_E001"] else "",
        wfh_share=agg["B08301_E021"] / agg["B08301_E001"] if agg["B08301_E001"] else "",
        zerocar=(agg["B25044_E003"] + agg["B25044_E010"]) / agg["B25044_E001"] if agg["B25044_E001"] else "",
        ba_plus=sum(agg[k] for k in ("B15003_E022", "B15003_E023", "B15003_E024", "B15003_E025")) / agg["B15003_E001"] if agg["B15003_E001"] else "",
        rail_mi=dist_mi, rail_name=st[nj][0], rail_net=st[nj][1]))
w = csv.DictWriter(open(REPO + "/analysis/precincts.csv", "w", newline=""), fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
print(len(out), "precincts; gov matched", sum(1 for o in out if o["gov_d"] != ""), file=sys.stderr)

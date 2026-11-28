"""Assemble RTM precinct results + precinct shapes for the five RTM counties.

Usage: pipeline/.venv/bin/python -I pipeline/assemble.py      (from the repo root; or pipeline/run.sh)
Writes build/region.pkl. All geometry in EPSG:2227 (CA State Plane III, US feet).
"""
import sys, json, re, csv, pickle, collections, heapq
import shapefile, openpyxl
from shapely.geometry import shape
from shapely import make_valid, force_2d, STRtree
from shapely.ops import unary_union, transform
from pyproj import Transformer

from pathlib import Path
R = str(Path(__file__).resolve().parent.parent); RAW = R + "/data/raw/"
Path(R, "build").mkdir(exist_ok=True)
T = Transformer.from_crs("EPSG:4326", "EPSG:2227", always_xy=True)
def proj(g): return transform(lambda x, y, z=None: T.transform(x, y), g)
def clean(g): return force_2d(make_valid(g)).buffer(0)
def gj(path): return json.load(open(path, encoding="utf-8-sig"))["features"]

prec = []  # dicts: county, id, geom, yes, no, reg, ballots
COUNTY = {"001": "Alameda", "013": "Contra Costa", "075": "San Francisco", "081": "San Mateo", "085": "Santa Clara"}

# ---------------- San Mateo (same build as the existing San Mateo page) ----------------
g = json.load(open(RAW + "smc/JURISDICTIONAL_BOUNDARIES_GEOJSON.json"))
cons = json.load(open(RAW + "smc/cons_all.json"))
groups = collections.defaultdict(list)
for f in g[2]["features"]: groups[cons[f["properties"]["Precinct_ID"]]].append(clean(shape(f["geometry"])))
res = collections.defaultdict(collections.Counter)
for x in csv.DictReader(open(RAW + "smc/52_ElectionResults_SF_11-23.csv")):
    if x["Contest_title"].startswith("Regional Transit"):
        p = x["Precinct_name"]; res[p][x["candidate_name"]] += int(x["total_votes"])
        if x["candidate_name"] == "YES": res[p]["reg"] += int(x["Reg_voters"]); res[p]["ballots"] += int(x["total_ballots"])
for k, gs in groups.items():
    r = res[k]; prec.append(dict(county="San Mateo", id=k, geom=unary_union(gs), yes=r["YES"], no=r["NO"], reg=r["reg"], ballots=r["ballots"]))
print("SMC", len(groups), sum(p["yes"] for p in prec), sum(p["no"] for p in prec))

# ---------------- Alameda: consolidated precinct layer + map-app results ----------------
ac = json.load(open(RAW + "ac/electionResults.json"))
race = ac["races"]["131"]["precincts"]
yid = next(k for k, v in ac["candidates"].items() if v["RACE_ID"] == "131" and v["name"].lower() == "yes")
nid = next(k for k, v in ac["candidates"].items() if v["RACE_ID"] == "131" and v["name"].lower() == "no")
acg = collections.defaultdict(list)
for f in gj(RAW + "ac/prec.geojson"): acg[f["properties"]["Precinct_ID"]].append(clean(proj(shape(f["geometry"]))))
n0 = len(prec)
for k, gs in acg.items():
    c = race.get(k, {}).get("candidates", {})
    prec.append(dict(county="Alameda", id=k, geom=unary_union(gs), yes=c.get(yid, {}).get("votes", 0), no=c.get(nid, {}).get("votes", 0), reg=None, ballots=None))
print("AC", len(acg), "results w/o shape", set(race) - set(acg), sum(p["yes"] for p in prec[n0:]), sum(p["no"] for p in prec[n0:]),
      "official", ac["candidates"][yid]["CAN_VOTES"], ac["candidates"][nid]["CAN_VOTES"])

# ---------------- Contra Costa: county precinct layer + Clarity ALL.json ----------------
summ = json.load(open(RAW + "cc/cc_summary.json"))
rtm = next(c for c in summ if "RTM" in c["C"]); K = rtm["K"]; yi, ni = rtm["CH"].index("YES"), rtm["CH"].index("NO")
ccres = {}
for p in json.load(open(RAW + "cc/cc_ALL.json"))["Contests"]:
    if K in p["C"] and p["A"] != "-1": v = p["V"][p["C"].index(K)]; ccres[p["A"]] = (v[yi], v[ni])
ccg = collections.defaultdict(list)
for fn in ("p0", "p1000"):
    for f in gj(RAW + f"cc/{fn}.geojson"): ccg[f["properties"]["sPrecinctID"]].append(clean(proj(shape(f["geometry"]))))
n0 = len(prec)
for k, gs in ccg.items():
    y, n = ccres.get(k, (0, 0))
    prec.append(dict(county="Contra Costa", id=k, geom=unary_union(gs), yes=y, no=n, reg=None, ballots=None))
print("CC", len(ccg), "results w/o shape", set(ccres) - set(ccg), sum(p["yes"] for p in prec[n0:]), sum(p["no"] for p in prec[n0:]), "official", rtm["V"])

# ---------------- San Francisco: Statement of Vote + Statewide Database precincts ----------------
wb = openpyxl.load_workbook(RAW + "sf/sov_20261123.xlsx", read_only=True)
sfres = {}
for ws in wb:
    rows = list(ws.iter_rows(values_only=True))
    if not any(r and r[0] and str(r[0]).strip() == "Measure RTM" for r in rows[:4]): continue
    cur = None
    for r in rows:
        if not r or r[0] is None: continue
        m = re.match(r"PCT (\d+)", str(r[0]))
        if m: cur = m.group(1); continue
        if r[0] == "Total" and cur: sfres[cur] = dict(yes=r[6], no=r[8], reg=r[1]); cur = None
sfg = {f["properties"]["PRECINCT"]: clean(proj(shape(f["geometry"]))) for f in gj(RAW + "swdb/mprec_075_p26_v01.geojson")}
n0 = len(prec)
for k, geom in sfg.items():
    r = sfres.get(k, dict(yes=0, no=0, reg=0))
    prec.append(dict(county="San Francisco", id=k, geom=geom, yes=r["yes"], no=r["no"], reg=r["reg"], ballots=None))
print("SF", len(sfg), "results", len(sfres), "w/o shape", set(sfres) - set(sfg), sum(p["yes"] for p in prec[n0:]), sum(p["no"] for p in prec[n0:]))

# ---------------- Santa Clara: Clarity detail.xml + reconstructed consolidations ----------------
x = open(RAW + "scc/detail.xml", encoding="utf-8-sig").read()
vt = x[:x.find("</VoterTurnout>")]
tv = {a: (int(b), int(c)) for a, b, c in re.findall(r'<Precinct name="([^"]+)" totalVoters="(\d+)" ballotsCast="(\d+)"', vt)}
i = re.search(r'<Contest key="\d+" text="Measure RTM', x).start(); j = x.find("</Contest>", i); c = x[i:j]
sccres = collections.defaultdict(collections.Counter)
for ch in re.split(r"(?=<Choice )", c)[1:]:
    lab = re.match(r'<Choice key="\d+" text="([^"]+)"', ch).group(1).upper()
    for name, v in re.findall(r'<Precinct name="([^"]+)" votes="(\d+)"', ch): sccres[name][lab] += int(v)
reg = {r["rgprec"]: int(r["totreg_r"]) for r in csv.DictReader(open(RAW + "swdb/c085_p26_registration_by_p26_rgprec.csv"))}
city = {}
for r in csv.DictReader(open(RAW + "swdb/c085_p26_srprec_to_city.csv")):
    if r["srprec"] not in city or int(r["n_in_city"]) > city[r["srprec"]][1]: city[r["srprec"]] = (r["city"], int(r["n_in_city"]))
city = {k: v[0] for k, v in city.items()}
base = {f["properties"]["PRECINCT"]: clean(proj(shape(f["geometry"]))) for f in gj(RAW + "swdb/mprec_085_p26_v01.geojson")}
ids = list(base); tree = STRtree([base[k] for k in ids])
nbr = collections.defaultdict(dict)
for a in ids:
    ga = base[a]
    for jx in tree.query(ga.buffer(20)):
        b = ids[jx]
        if b <= a: continue
        L = ga.boundary.intersection(base[b].buffer(15)).length
        if L > 60: nbr[a][b] = L; nbr[b][a] = L
f_scale = sum(v[0] for v in tv.values()) / sum(reg.values())
assign = {h: h for h in tv}
cur = {h: reg.get(h, 0) for h in tv}
target = {h: tv[h][0] / f_scale for h in tv}
def grow(same_city, use_reg):
    changed = True
    while changed:
        changed = False
        # groups ordered by remaining deficit; each takes its best-fitting neighbour
        for h in sorted(tv, key=lambda h: -(target[h] - cur[h])):
            deficit = target[h] - cur[h]
            if use_reg and deficit <= 0: continue
            cand = {}
            for b in grp[h]:
                for nb, L in nbr[b].items():
                    if nb in assign: continue
                    if same_city and city.get(nb) != city.get(h): continue
                    if use_reg and reg.get(nb, 0) == 0: continue
                    cand[nb] = cand.get(nb, 0) + L
            if not cand: continue
            if use_reg:
                nb = min(cand, key=lambda b: (abs(deficit - reg.get(b, 0)) if reg.get(b, 0) <= deficit * 1.5 else 1e12, -cand[b]))
                if reg.get(nb, 0) > deficit * 1.5: continue
            else:
                nb = max(cand, key=cand.get)
            assign[nb] = h; grp[h].append(nb); cur[h] += reg.get(nb, 0); changed = True
grp = collections.defaultdict(list)
for h in tv: grp[h].append(h)
grow(True, True)
grow(False, True)
# whatever populated precincts remain go to the adjacent group with the largest deficit, then zero-reg fill by border
def leftover():
    changed = True
    while changed:
        changed = False
        for b in ids:
            if b in assign: continue
            opts = {assign[n]: L for n, L in nbr[b].items() if n in assign}
            if not opts: continue
            if reg.get(b, 0):
                h = max(opts, key=lambda h: (city.get(h) == city.get(b), target[h] - cur[h]))
            else:
                h = max(opts, key=lambda h: (city.get(h) == city.get(b), opts[h]))
            assign[b] = h; grp[h].append(b); cur[h] += reg.get(b, 0); changed = True
leftover()
orphans = [b for b in ids if b not in assign]
err = sorted(abs(cur[h] - target[h]) / max(target[h], 1) for h in tv if target[h] > 50)
print("SCC homes", len(tv), "base", len(ids), "orphans", len(orphans), "orphan reg", sum(reg.get(b, 0) for b in orphans),
      "reg-fit error median %.1f%%, 90th %.1f%%, within 10%%: %d of %d" % (100 * err[len(err) // 2], 100 * err[int(len(err) * .9)], sum(e < .1 for e in err), len(err)))
n0 = len(prec)
for h, members in grp.items():
    r = sccres[h]
    prec.append(dict(county="Santa Clara", id=h, geom=unary_union([base[b] for b in members]), yes=r["YES"], no=r["NO"], reg=tv[h][0], ballots=tv[h][1],
                     members=members, fit=(cur[h] * f_scale) / tv[h][0] if tv[h][0] else None))
for b in orphans: prec.append(dict(county="Santa Clara", id=b, geom=base[b], yes=0, no=0, reg=0, ballots=0))
print("SCC", sum(p["yes"] for p in prec[n0:]), sum(p["no"] for p in prec[n0:]))

# ---------------- context layers ----------------
# shoreline-clipped (cartographic) county outlines; drop the Farallon Islands
FARX = T.transform(-122.56, 37.7)[0]
def mainland(g): return unary_union([q for q in getattr(g, "geoms", [g]) if q.centroid.x > FARX])
counties = {f["properties"]["NAME"]: mainland(clean(proj(shape(f["geometry"])))) for f in gj(RAW + "tiger/counties5_cb500k.geojson")}
region = unary_union(list(counties.values()))
water = []
for fp in COUNTY:
    r = shapefile.Reader(RAW + f"tiger/aw_{fp}/tl_2024_06{fp}_areawater.shp")
    for sr in r.iterShapeRecords():
        a = sr.record.as_dict()
        if a["MTFCC"] in ("H2051", "H2053") or a["AWATER"] > 400_000:
            water.append(clean(proj(shape(sr.shape.__geo_interface__))))
water = unary_union(water).buffer(30).buffer(-30)
places = []
r = shapefile.Reader(RAW + "tiger/place/tl_2024_06_place.shp")
rb = region.bounds
for sr in r.iterShapeRecords():
    a = sr.record.as_dict()
    if a["LSAD"] not in ("25", "43"): continue  # incorporated cities and towns only
    gg = clean(proj(shape(sr.shape.__geo_interface__)))
    if not gg.intersects(region): continue
    lp = gg.difference(water)
    if lp.intersection(region).area > .5 * lp.area: places.append((a["NAME"], gg))
print("places", len(places))
ptree = STRtree([g for _, g in places])
for p in prec:
    gg = p["geom"].intersection(region); best, ba = None, 0
    if gg.is_empty: p["city"] = None; continue
    for jx in ptree.query(gg):
        ar = places[jx][1].intersection(gg).area
        if ar > ba: best, ba = places[jx][0], ar
    p["city"] = best if best and ba > .5 * gg.area else None
pickle.dump(dict(prec=prec, counties=counties, water=water, places=places), open(R + "/build/region.pkl", "wb"))
tot = collections.defaultdict(collections.Counter)
for p in prec: tot[p["county"]].update(dict(yes=p["yes"], no=p["no"]))
for k, v in tot.items(): print(f"{k:15s} {v['yes']:8d} {v['no']:8d} {100*v['yes']/(v['yes']+v['no']):.1f}%")
a = sum(v["yes"] for v in tot.values()); b = sum(v["no"] for v in tot.values()); print("REGION", a, b, f"{100*a/(a+b):.2f}%")

"""Static PNG maps + page data for the five-county RTM maps.

Usage: pipeline/.venv/bin/python -I pipeline/render.py      (after assemble.py)
"""
import sys, pickle, collections, json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.patches import PathPatch, Patch
from matplotlib.lines import Line2D
from matplotlib.path import Path
from shapely.geometry import MultiPolygon, box
from shapely.ops import unary_union, transform
from pyproj import Transformer

from pathlib import Path as FPath
R = str(FPath(__file__).resolve().parent.parent); OUT = R + "/build/"
D = pickle.load(open(OUT + "region.pkl", "rb"))
prec, counties, water, places = D["prec"], D["counties"], D["water"], D["places"]

plt.rcParams.update({"font.family": "Helvetica", "font.size": 10})
FG = "#17212b"; MUTED = "#5b6672"; EDGE = "#26313b"
BINS = [(0, 45, "#c4602b", "Under 45% (No)"), (45, 50, "#f0ae84", "45–50% (No)"),
        (50, 55, "#d6e6f5", "50–55%"), (55, 60, "#a9cbec", "55–60%"), (60, 65, "#6fa7dc", "60–65%"),
        (65, 70, "#3b7fc4", "65–70%"), (70, 101, "#1c579a", "70% or more")]
EMPTY = "#e4e7ea"; CTXF = "#f1f2f4"; CTXL = "#b9c0c7"
def binof(p):
    if p is None: return EMPTY
    for lo, hi, c, l in BINS:
        if lo <= p < hi: return c
def pct(y, n): return 100 * y / (y + n) if y + n else None
halo = [pe.withStroke(linewidth=1.8, foreground="white")]
def polys(g):
    out = []
    for geom in getattr(g, "geoms", [g]):
        if geom.geom_type == "Polygon": out.append(geom)
        elif geom.geom_type in ("MultiPolygon", "GeometryCollection"): out += polys(geom)
    return out
def draw(ax, g, **kw):
    for pg in polys(g):
        if pg.is_empty: continue
        verts, codes = [], []
        for ring in [pg.exterior, *pg.interiors]:
            xy = list(ring.coords); verts += xy
            codes += [Path.MOVETO] + [Path.LINETO] * (len(xy) - 2) + [Path.CLOSEPOLY]
        ax.add_patch(PathPatch(Path(verts, codes), **kw))
def legend(ax, loc, extra=(), title="RTM Yes share", **kw):
    h = [Patch(facecolor=c, edgecolor=EDGE, lw=.5, label=l) for lo, hi, c, l in reversed(BINS)] + list(extra)
    lg = ax.legend(handles=h, loc=loc, frameon=True, framealpha=.96, edgecolor="#d5dadf", fontsize=8.5,
                   title=title, title_fontsize=9, borderpad=.8, **kw)
    lg._legend_box.align = "left"
    lg.set_zorder(20)  # above the station markers
def north(ax, x=.95, y=.975):
    ax.annotate("N", xy=(x, y), xytext=(x, y - .05), xycoords="axes fraction", textcoords="axes fraction",
                ha="center", va="top", fontsize=9, color=MUTED, weight="bold",
                arrowprops=dict(arrowstyle="-|>", color=MUTED, lw=1.2))
def scalebar(ax, x0, y0, miles, label):
    ft = miles * 5280
    ax.plot([x0, x0 + ft], [y0, y0], color=FG, lw=2, solid_capstyle="butt")
    ax.text(x0 + ft / 2, y0 + ft * .04, label, ha="center", va="bottom", fontsize=8, color=FG)
def opened(g, d=300):
    g = g.buffer(-d).buffer(d)
    keep = [q for q in polys(g) if q.length and 2 * q.area / q.length > 450]
    return MultiPolygon(keep) if keep else g
# Watermark in the style of the blog's charts (../charts/style.py): the page's short URL, IBM Plex Sans in the charts'
# grey, bottom right. Sized a step below the charts' (13 pt on 8 in) because it sits on a dense map rather than in a
# footer; a white outline keeps it legible there.
WATERMARK = "maxmautner.com/rtm-results"
from matplotlib import font_manager as _fm
WM_FONT = FPath(R) / "site/og/fonts/IBMPlexSans.ttf"
WM_GREY = "#8a8680"
def save(fig, name):
    # credit line on every static map, so a screenshot or a reposted PNG still points back to the page
    for ax in fig.axes[:1]:
        size = 9.5 * fig.get_figwidth() / 8
        fp = _fm.FontProperties(fname=str(WM_FONT), size=size) if WM_FONT.exists() else _fm.FontProperties(size=size)
        t = ax.text(.995, .006, WATERMARK, transform=ax.transAxes, ha="right", va="bottom", fontproperties=fp, color=WM_GREY, zorder=30)
        t.set_path_effects([pe.withStroke(linewidth=size * .35, foreground="white")])
    fig.savefig(OUT + name, dpi=170, bbox_inches="tight", facecolor="white", pad_inches=.05); plt.close(fig)
def label(ax, x, y, text, fs=7.6, color=FG, weight="normal", style="normal"):
    t = ax.text(x, y, text, ha="center", va="center", fontsize=fs, color=color, weight=weight, style=style, zorder=8, linespacing=1.05)
    t.set_path_effects(halo)

# land-only geometry
LAND = unary_union(list(counties.values())).buffer(400)
def land(g): return g.intersection(LAND).difference(water)
for p in prec: p["land"] = land(p["geom"].buffer(8).buffer(-8))
counties = {k: g.difference(water).buffer(-400).buffer(400) for k, g in counties.items()}
region = unary_union(list(counties.values()))
place_geo = {}
for n, g in places: place_geo[n] = land(g)
for p in prec: p["pct"] = pct(p["yes"], p["no"])

# ---------- city / unincorporated aggregation ----------
agg = collections.defaultdict(collections.Counter)
for p in prec:
    key = (p["county"], p["city"] or "Unincorporated")
    agg[key].update(dict(yes=p["yes"], no=p["no"]))
ctot = collections.defaultdict(collections.Counter)
for p in prec: ctot[p["county"]].update(dict(yes=p["yes"], no=p["no"]))
city_county = {}
for (c, n), v in agg.items():
    if n != "Unincorporated": city_county.setdefault(n, []).append((v["yes"] + v["no"], c))
city_county = {n: max(v)[1] for n, v in city_county.items()}
# a city's area belongs to the county holding most of its votes; combine votes across county lines
cityv = collections.defaultdict(collections.Counter)
for (c, n), v in agg.items():
    if n != "Unincorporated": cityv[n].update(v)

tr = Transformer.from_crs("EPSG:4326", "EPSG:2227", always_xy=True)
def proj_ll(g): return transform(lambda x, y, z=None: tr.transform(x, y), g)
def stations():
    """BART and Caltrain stations from OpenStreetMap (data/raw/transit/stations_osm.json, Overpass API, Nov 28 2026).
    One point per system and station name; nodes of the same station within 400 m are averaged."""
    raw = json.loads((FPath(R) / "data/raw/transit/stations_osm.json").read_text())["elements"]
    groups = {}
    for el in raw:
        t = el["tags"]; nm = t.get("name", "").strip()
        if not nm or "Transfer" in nm: continue
        net = t.get("network", "") + " " + t.get("operator", "")
        for sys_, key in (("BART", "BART"), ("Caltrain", "Caltrain")):
            if key in net or (sys_ == "BART" and "Rapid Transit" in net) or (sys_ == "Caltrain" and "Peninsula Corridor" in net):
                g = groups.setdefault((sys_, nm), [])
                if not g or abs(g[0][0] - el["lon"]) + abs(g[0][1] - el["lat"]) < .006: g.append((el["lon"], el["lat"]))
    feats = []
    for (sys_, nm), pts in sorted(groups.items()):
        lon = round(sum(p[0] for p in pts) / len(pts), 5); lat = round(sum(p[1] for p in pts) / len(pts), 5)
        nm = nm.replace("San Francisco 4th & King Street", "San Francisco (4th & King)")
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]}, "properties": {"name": nm, "sys": sys_}})
    return {"type": "FeatureCollection", "features": feats}




def rail_lines():
    """BART track from OpenStreetMap (data/raw/transit/lines_bart.json, Overpass API: the ways of BART's route relations)
    and Caltrain route shapes from its GTFS feed. Returns {system: shapely geometry in EPSG:2227}, merged and simplified."""
    from shapely.geometry import LineString
    from shapely.ops import linemerge
    out = {}
    import csv as _csv
    T = FPath(R) / "data/raw/transit"
    for sys_ in ("BART", "Caltrain"):
        segs = []
        if sys_ == "BART":
            for el in json.loads((T / "lines_bart.json").read_text())["elements"]:
                pts = [tr.transform(q["lon"], q["lat"]) for q in el.get("geometry", [])]
                if len(pts) > 1: segs.append(LineString(pts))
        else:
            # Caltrain: route shapes from the agency's GTFS feed (caltrain_gtfs/, Trillium, Nov 13 2026). OpenStreetMap's
            # Overpass servers timed out on the Caltrain query; the GTFS shapes follow the same track.
            train_routes = {r["route_id"] for r in _csv.DictReader(open(T / "caltrain_gtfs/routes.txt")) if r["route_type"] == "2"}
            shape_ids = {t["shape_id"] for t in _csv.DictReader(open(T / "caltrain_gtfs/trips.txt")) if t["route_id"] in train_routes}
            pts = collections.defaultdict(list)
            for r in _csv.DictReader(open(T / "caltrain_gtfs/shapes.txt")):
                if r["shape_id"] in shape_ids: pts[r["shape_id"]].append((int(r["shape_pt_sequence"]), float(r["shape_pt_lon"]), float(r["shape_pt_lat"])))
            for sid, ps in pts.items():
                ps.sort(); segs.append(LineString([tr.transform(x, y) for _, x, y in ps]))
        # double track sits a few feet apart, which reads as one line at these scales
        out[sys_] = linemerge(unary_union(segs)).simplify(25)
    return out
RAIL = rail_lines()
RAIL_COLOR = {"BART": "#3a3f44", "Caltrain": "#d0262f"}
def draw_rail(ax, lw=1.2, within=None):
    for sys_, g in RAIL.items():
        gg = g.intersection(within) if within is not None else g
        for ln in getattr(gg, "geoms", [gg]):
            if ln.is_empty or ln.geom_type != "LineString": continue
            x, y = ln.xy
            ax.plot(x, y, color="white", lw=lw + 1.6, solid_capstyle="round", zorder=6)
            ax.plot(x, y, color=RAIL_COLOR[sys_], lw=lw, solid_capstyle="round", zorder=6.5)
STATIONS = stations()
json.dump(STATIONS, open(OUT + "stations.geojson", "w"), separators=(",", ":"))
ST_COLOR = {"BART": "#111111", "Caltrain": "#d0262f"}
ST_PTS = [(f["properties"]["sys"], f["properties"]["name"], tr.transform(*f["geometry"]["coordinates"])) for f in STATIONS["features"]]
def draw_stations(ax, ms=3.2, mew=1.1, within=None):
    from shapely.geometry import Point
    for sys_, nm, (x, y) in ST_PTS:
        if within is not None and not within.contains(Point(x, y)): continue
        ax.plot(x, y, "o", ms=ms, mfc="white", mec=ST_COLOR[sys_], mew=mew, zorder=7)  # under the city labels, whose thin halo leaves the ring visible
def station_handles(ms=6):
    return [Line2D([0], [0], color=RAIL_COLOR[k] if k in RAIL else "none", lw=1.6, marker="o", ms=ms, mfc="white", mec=ST_COLOR[k], mew=1.6,
                   label=f"{k} line and stations" if k in RAIL else f"{k} station") for k in ("BART", "Caltrain")]

# ---------- 1. Region precinct map ----------
rb = region.bounds; pad = 6000
def region_frame(ax):
    for k, g in counties.items(): draw(ax, g.simplify(80), facecolor="none", edgecolor=FG, lw=1.3, zorder=4)
    ax.set_xlim(rb[0] - pad, rb[2] + pad); ax.set_ylim(rb[1] - pad, rb[3] + pad); ax.set_aspect("equal"); ax.axis("off")
    north(ax, x=.96, y=.98); scalebar(ax, rb[2] - 70000, rb[3] - 6000, 10, "10 miles")
CLAB = {"San Francisco": (-122.50, 37.80), "San Mateo": (-122.43, 37.38), "Santa Clara": (-121.62, 37.19),
        "Alameda": (-121.80, 37.62), "Contra Costa": (-121.86, 38.06)}
tr = Transformer.from_crs("EPSG:4326", "EPSG:2227", always_xy=True)
def county_labels(ax, with_pct=True):
    for k, (lon, lat) in CLAB.items():
        x, y = tr.transform(lon, lat); v = ctot[k]
        label(ax, x, y, f"{k.upper()}\n{pct(v['yes'], v['no']):.1f}%" if with_pct else k.upper(), fs=9.5, weight="bold")
fig, ax = plt.subplots(figsize=(9.5, 11))
for p in prec:
    draw(ax, opened(p["land"], 120).simplify(70), facecolor=binof(p["pct"]), edgecolor=EDGE, lw=.12, zorder=2)
region_frame(ax); county_labels(ax); draw_rail(ax, lw=1.0); draw_stations(ax)
legend(ax, "lower left", extra=[Patch(facecolor=EMPTY, edgecolor=EDGE, lw=.5, label="No votes cast"),
       Line2D([0], [0], color=FG, lw=1.3, label="County line"), *station_handles()])
save(fig, "map_region_precincts.png")
# Link preview image (site/og/make_og.py): the precinct map alone, full bleed at 1200x630 on a dark ground with water
# and neighboring land, so the Bay reads as the Bay. No text: Slack, Bluesky and iMessage print the page title and
# description beside the image, and Slack's desktop card crops it to a centered square, which this framing survives.
import json as _json
from shapely.geometry import shape as _shape
OG_W, OG_H = 1200, 630
WATER, LAND, LAND_EDGE = "#1d2830", "#2c2925", "#3d3833"
ctx = [proj_ll(_shape(f["geometry"]).buffer(0)) for f in _json.load(open(FPath(R) / "data/raw/tiger/context_counties.geojson"))["features"]]  # already shoreline-clipped
fig = plt.figure(figsize=(OG_W / 100, OG_H / 100), dpi=100)
ax = fig.add_axes([0, 0, 1, 1]); ax.set_facecolor(WATER)
for g in ctx: draw(ax, g.simplify(120), facecolor=LAND, edgecolor=LAND_EDGE, lw=.6, zorder=1)
for p in prec:
    draw(ax, opened(p["land"], 120).simplify(70), facecolor=binof(p["pct"]), edgecolor="#1a1714", lw=.1, zorder=2)
for k, g in counties.items(): draw(ax, g.simplify(80), facecolor="none", edgecolor="#f1efe9", lw=.9, zorder=4)
cy = (rb[1] + rb[3]) / 2; h = (rb[3] - rb[1]) * 1.06; w = h * OG_W / OG_H; cx = (rb[0] + rb[2]) / 2
ax.set_xlim(cx - w / 2, cx + w / 2); ax.set_ylim(cy - h / 2, cy + h / 2); ax.set_aspect("auto"); ax.axis("off")
fig.savefig(OUT + "og_map.png", dpi=100, facecolor=WATER); plt.close(fig)

# ---------- 2. Region city map ----------
fig, ax = plt.subplots(figsize=(9.5, 11))
for k, g in counties.items(): draw(ax, g.simplify(80), facecolor="#f4f5f6", edgecolor="#c9cfd5", lw=.4, hatch="////", zorder=1)
for n, g in place_geo.items():
    v = cityv.get(n)
    if not v or v["yes"] + v["no"] == 0: continue
    draw(ax, opened(g).simplify(50), facecolor=binof(pct(v["yes"], v["no"])), edgecolor=EDGE, lw=.5, zorder=2)
region_frame(ax); county_labels(ax, with_pct=False)
BIG = [n for n in sorted(cityv, key=lambda n: -(cityv[n]["yes"] + cityv[n]["no"])) if n != "San Francisco"][:14]
for n in BIG:
    big = max(polys(place_geo[n]), key=lambda q: q.area); pt = big.representative_point()
    label(ax, pt.x, pt.y - (0 if n not in CLAB else 9000), f"{n}\n{pct(cityv[n]['yes'], cityv[n]['no']):.0f}%", fs=7.2)
draw_rail(ax, lw=1.0); draw_stations(ax)
legend(ax, "lower left", extra=[Patch(facecolor="#f4f5f6", edgecolor="#a9b1b9", hatch="////", label="Unincorporated"), *station_handles()])
save(fig, "map_region_cities.png")

# ---------- 3. Per-county precinct maps ----------
LABELS = {
    "Alameda": ["Oakland", "Berkeley", "Fremont", "Hayward", "San Leandro", "Alameda", "Livermore", "Pleasanton", "Dublin", "Union City", "Newark", "Emeryville", "Albany", "Piedmont"],
    "Contra Costa": ["Richmond", "Concord", "Walnut Creek", "Antioch", "Pittsburg", "Brentwood", "San Ramon", "Danville", "Martinez", "Pleasant Hill", "Lafayette", "Orinda", "Moraga", "El Cerrito", "Hercules", "Pinole", "Oakley", "Clayton"],
    "Santa Clara": ["San Jose", "Palo Alto", "Mountain View", "Sunnyvale", "Santa Clara", "Cupertino", "Milpitas", "Los Gatos", "Saratoga", "Campbell", "Los Altos", "Morgan Hill", "Gilroy", "Monte Sereno", "Los Altos Hills"],
    "San Mateo": ["Daly City", "South San Francisco", "Pacifica", "San Bruno", "Millbrae", "Burlingame", "San Mateo", "Foster City", "Belmont", "San Carlos", "Redwood City", "Menlo Park", "East Palo Alto", "Half Moon Bay", "Woodside"],
    "San Francisco": [],
}
SFN = {"Sunset": (-122.495, 37.752), "Richmond": (-122.484, 37.779), "Mission": (-122.416, 37.760), "Bayview": (-122.390, 37.731),
       "Downtown": (-122.403, 37.790), "Marina": (-122.437, 37.801), "Excelsior": (-122.430, 37.722), "Castro": (-122.437, 37.761),
       "Sea Cliff /\nPresidio Hts": (-122.462, 37.785), "St. Francis Wood": (-122.468, 37.734), "Tenderloin": (-122.414, 37.784), "Chinatown": (-122.407, 37.795)}
LPOS = {"Menlo Park": (-122.180, 37.452), "East Palo Alto": (-122.128, 37.468), "Palo Alto": (-122.135, 37.445), "Los Altos": (-122.105, 37.372), "Berkeley": (-122.262, 37.862), "Albany": (-122.300, 37.892),
        "Emeryville": (-122.300, 37.836), "Los Gatos": (-121.965, 37.228), "Piedmont": (-122.228, 37.823)}
for lst in LABELS.values():
    for n in ("Los Altos Hills", "Monte Sereno"):
        if n in lst: lst.remove(n)
FILES = {}
for cname, labs in LABELS.items():
    cg = counties[cname]; b = cg.bounds; padc = 2500 if cname == "San Francisco" else 4500
    win = box(b[0] - padc, b[1] - padc, b[2] + padc, b[3] + padc)
    w, h = b[2] - b[0], b[3] - b[1]
    fig, ax = plt.subplots(figsize=(10, 10 * min(1.25, max(.75, h / w))))
    for k, g in counties.items():
        if k != cname:
            gi = g.intersection(win)
            if not gi.is_empty: draw(ax, gi.simplify(60), facecolor=CTXF, edgecolor=CTXL, lw=.7, zorder=1)
    simp = 12 if cname == "San Francisco" else 40
    for p in prec:
        if p["county"] != cname: continue
        draw(ax, opened(p["land"], 60 if cname == "San Francisco" else 120).simplify(simp), facecolor=binof(p["pct"]), edgecolor=EDGE,
             lw=.35 if cname == "San Francisco" else .22, zorder=2)
    if cname != "San Francisco":
        for n, g in place_geo.items():
            if city_county.get(n) == cname:
                draw(ax, opened(g).simplify(50), facecolor="none", edgecolor=FG, lw=1.0, zorder=3)
    draw(ax, cg.simplify(50), facecolor="none", edgecolor=FG, lw=1.5, zorder=4)
    for n in labs:
        if n not in place_geo: continue
        v = cityv[n]
        if n in LPOS: x, y = tr.transform(*LPOS[n])
        else:
            pt = max(polys(place_geo[n].intersection(cg)), key=lambda q: q.area).representative_point(); x, y = pt.x, pt.y
        label(ax, x, y, f"{n}\n{pct(v['yes'], v['no']):.0f}%", fs=7.6)
    if cname == "San Francisco":
        for n, (lon, lat) in SFN.items():
            x, y = tr.transform(lon, lat); label(ax, x, y, n, fs=7.4, color=FG, style="italic")
    v = ctot[cname]
    ax.set_xlim(win.bounds[0], win.bounds[2]); ax.set_ylim(win.bounds[1], win.bounds[3]); ax.set_aspect("equal"); ax.axis("off")
    extra = [Patch(facecolor=EMPTY, edgecolor=EDGE, lw=.5, label="No votes cast")]
    if cname != "San Francisco": extra.append(Line2D([0], [0], color=FG, lw=1.0, label="City limits"))
    draw_rail(ax, lw=1.8 if cname == "San Francisco" else 1.4, within=win.intersection(cg.buffer(4000)))  # near this county only, clear of the scale bar
    draw_stations(ax, ms=5.5 if cname == "San Francisco" else 4.6, mew=1.6, within=cg.buffer(1500))  # this county's stations only
    extra += station_handles()
    if cname in ("San Francisco", "Contra Costa"): legend(ax, "center left", extra=extra, bbox_to_anchor=(1.0, .4))
    else: legend(ax, "lower left", extra=extra)
    mi = 1 if cname == "San Francisco" else 5
    north(ax); scalebar(ax, win.bounds[2] - mi * 5280 - padc, win.bounds[3] - padc * .6, mi, f"{mi} mile" + ("s" if mi > 1 else ""))
    fn = "map_" + cname.lower().replace(" ", "_") + ".png"; save(fig, fn); FILES[cname] = fn
    print("rendered", fn)

# ---------- page data ----------
def stats(c):
    ps = [p for p in prec if p["county"] == c and p["pct"] is not None and p["yes"] + p["no"] >= 20]
    return dict(n=len(ps), no_major=sum(p["pct"] < 50 for p in ps), ge70=sum(p["pct"] >= 70 for p in ps))
cities_out = []
for n, v in cityv.items():
    cities_out.append(dict(name=n, county=city_county[n], yes=v["yes"], no=v["no"], pct=pct(v["yes"], v["no"])))
for (c, n), v in agg.items():
    if n == "Unincorporated": cities_out.append(dict(name=f"Unincorporated {c}", county=c, yes=v["yes"], no=v["no"], pct=pct(v["yes"], v["no"]), uninc=True))
json.dump(dict(counties={k: dict(yes=v["yes"], no=v["no"], pct=pct(v["yes"], v["no"]), **stats(k)) for k, v in ctot.items()},
               cities=cities_out, files=FILES), open(OUT + "pagedata.json", "w"), indent=1)

# ---------- GeoJSON for the interactive map (WGS84) ----------
back = Transformer.from_crs("EPSG:2227", "EPSG:4326", always_xy=True)
def ll(g, tol):
    g = g.simplify(tol)
    g = transform(lambda x, y, z=None: back.transform(x, y), g)
    return transform(lambda x, y, z=None: (round(x, 5), round(y, 5)), g)
from shapely.geometry import mapping
feats = []
for p in prec:
    g = p["land"]
    if g.is_empty: continue
    props = dict(c=p["county"], id=p["id"], y=p["yes"], n=p["no"], t=p["city"] or "Unincorporated")
    if p["county"] == "Santa Clara" and p.get("members"): props["m"] = len(p["members"])
    feats.append(dict(type="Feature", properties=props, geometry=mapping(ll(g, 25))))
json.dump(dict(type="FeatureCollection", features=feats), open(OUT + "precincts.geojson", "w"), separators=(",", ":"))
cf = []
for n, g in place_geo.items():
    v = cityv.get(n)
    if not v: continue
    cf.append(dict(type="Feature", properties=dict(name=n, c=city_county[n], y=v["yes"], n=v["no"]), geometry=mapping(ll(opened(g), 60))))
for (c, n), v in agg.items():
    if n != "Unincorporated": continue
    ug = counties[c].difference(unary_union([g for nn, g in place_geo.items()]))
    cf.append(dict(type="Feature", properties=dict(name=f"Unincorporated {c}", c=c, y=v["yes"], n=v["no"], u=1), geometry=mapping(ll(opened(ug), 60))))
json.dump(dict(type="FeatureCollection", features=cf), open(OUT + "cities.geojson", "w"), separators=(",", ":"))
json.dump(dict(type="FeatureCollection", features=[dict(type="Feature", properties=dict(sys=k), geometry=mapping(ll(g, 30))) for k, g in RAIL.items()]),
          open(OUT + "lines.geojson", "w"), separators=(",", ":"))
json.dump(dict(type="FeatureCollection", features=[dict(type="Feature", properties=dict(name=k), geometry=mapping(ll(g, 60))) for k, g in counties.items()]),
          open(OUT + "counties.geojson", "w"), separators=(",", ":"))
print("done")

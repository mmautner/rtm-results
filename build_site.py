"""Build the static site into dist/<base>/.

    python3 build_site.py          # build
    python3 build_site.py --dev    # also write a local stand-in for maxmautner.com's stylesheet

Reads build/ (made by pipeline/run.sh): pagedata.json, precincts/cities/counties .geojson and the map PNGs.
Pages: index (interactive map, county and city results, static maps) and methodology.
"""
import argparse
import datetime
import hashlib
import html
import json
import re
import shutil
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).parent
SITE = ROOT / "site"
BUILD = ROOT / "build"
DIST = ROOT / "dist"
CFG = json.loads((SITE / "config.json").read_text())
BASE = CFG["base"]
OUT = DIST / BASE.strip("/")
e = html.escape

PD = json.loads((BUILD / "pagedata.json").read_text())
C = PD["counties"]
CITIES = PD["cities"]
TY = sum(c["yes"] for c in C.values()); TN = sum(c["no"] for c in C.values()); TP = 100 * TY / (TY + TN)
ORDER = sorted(C, key=lambda k: -C[k]["pct"])
INC = [c for c in CITIES if not c.get("uninc")]
INC_SORTED = sorted(INC, key=lambda c: -c["pct"])
NO_CITIES = sorted([c for c in INC if c["pct"] < 50], key=lambda c: c["pct"])
MAPFILES = {"region_precincts": "map_region_precincts.png", "region_cities": "map_region_cities.png",
            **{k: "map_" + k.lower().replace(" ", "_") + ".png" for k in C}}


def version():
    h = hashlib.sha256()
    for p in sorted([*(SITE / "static").iterdir(), BUILD / "pagedata.json", BUILD / "precincts.geojson", BUILD / "stations.geojson", BUILD / "lines.geojson",
                     BUILD / "og_map.png", ROOT / "build_site.py", SITE / "config.json"]):
        h.update(p.read_bytes())
    return h.hexdigest()[:10]


VER = version()
n = lambda v: f"{v:,}"
f1 = lambda v: f"{v:.1f}%"


def long_date(iso):
    d = datetime.date.fromisoformat(iso)
    return f"{d:%B} {d.day}, {d.year}"


def short_date(iso):
    d = datetime.date.fromisoformat(iso)
    return f"{d:%b} {d.day}"


def city(name): return next(c for c in CITIES if c["name"] == name)
def cp(name): return f1(city(name)["pct"])
def clist(lst): return ", ".join(f"{e(c['name'])} ({f1(c['pct'])})" for c in lst)


DATES = sorted(set(CFG["counts_as_of"].values()))
COUNT_LINE = ("certified results" if CFG["certified"] else
              f"semi-official counts of {short_date(DATES[0])}" + (f"–{datetime.date.fromisoformat(DATES[-1]).day}" if len(DATES) > 1 else ""))


# ------------------------------------------------------------------ page chrome (same as san-mateo-speeds)
HEADER = """<header role="banner">
  <a href="/" class="site-title">Max Mautner</a>
  <nav role="navigation"><ul>
    <li><a href="/writing/">Essays</a></li>
    <li><a href="/tools/" class="active">Tools</a></li>
    <li><a href="/about/">About</a></li>
    <li><a href="/subscribe/" class="nav-button">Subscribe</a></li>
    <li><button class="dark-mode-toggle" id="darkModeToggle" aria-label="Toggle dark mode">
      <svg class="icon-sun" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="12" cy="12" r="5"/><path d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42"/></svg>
      <svg class="icon-moon" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>
    </button></li>
  </ul></nav>
</header>
<script>(function(){var t=document.getElementById('darkModeToggle'),r=document.documentElement;t.addEventListener('click',function(){var d=r.getAttribute('data-theme')!=='dark';r.setAttribute('data-theme',d?'dark':'light');try{localStorage.setItem('theme',d?'dark':'light')}catch(e){}});})();</script>"""


def analytics():
    """The same Google Analytics tag as maxmautner.com (_includes/analytics.html in the blog)."""
    key = CFG.get("google_analytics_key")
    if not key: return ""
    return f"""<script async src="https://www.googletagmanager.com/gtag/js?id={key}"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', '{key}');
  </script>"""


def head(title, description, path, scripts=()):
    page_url = f"{CFG['site_url']}{path}"
    scripts = ("analytics.js", *scripts)
    # rendered by site/og/make_og.py; versioned so link unfurlers (Slack, iMessage) fetch it fresh after each deploy
    img = f"{CFG['site_url']}{BASE}og/index.png?v={VER}"
    js = "\n".join(f'  <script defer src="{BASE}static/{s}?v={VER}"></script>' for s in scripts)
    return f"""<!DOCTYPE html>
<html lang="en" data-base="{BASE}" data-version="{VER}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <script>(function(){{var s=null;try{{s=localStorage.getItem('theme')}}catch(e){{}}var r=document.documentElement;r.setAttribute('data-theme',s||(matchMedia('(prefers-color-scheme: light)').matches?'light':'dark'));}})();</script>
  <title>{e(title)}</title>
  <meta name="description" content="{e(description)}">
  <link rel="canonical" href="{e(page_url)}">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="Max Mautner">
  <meta property="og:title" content="{e(title)}">
  <meta property="og:description" content="{e(description)}">
  <meta property="og:url" content="{e(page_url)}">
  <meta property="og:image" content="{e(img)}">
  <meta property="og:image:type" content="image/png">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="{e(description)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{e(title)}">
  <meta name="twitter:description" content="{e(description)}">
  <meta name="twitter:image" content="{e(img)}">
  {analytics()}
  <link rel="icon" href="/favicon.png">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Newsreader:opsz,wght@6..72,400;6..72,500;6..72,600;6..72,700&family=IBM+Plex+Sans:wght@400;500;600&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="{BASE}static/rtm.css?v={VER}">
  <link rel="stylesheet" href="{CFG['site_css']}">
  <link rel="preconnect" href="https://tiles.openfreemap.org" crossorigin>
{js}
</head>
<body>
<main role="main">
{HEADER}"""


FOOT = "</main>\n</body>\n</html>\n"


def small_print():
    issue = "mailto:" + CFG["contact_email"] + "?" + urllib.parse.urlencode(
        {"subject": "Possible error: RTM results map"}, quote_via=urllib.parse.quote)
    status = ("Counts are certified." if CFG["certified"] else
              "Counts are semi-official; counties must certify by December 3, 2026, and this page will be updated after that.")
    return f"""<footer class="rt-foot">
  <p>Results: each county's own precinct results files. Precinct shapes: the counties and the Statewide Database. <a href="{BASE}methodology/">How this was made</a>.</p>
  <p>Made by <a href="/about/">Max Mautner</a>. <a href="{e(CFG['repo_url'])}">The data and code are public</a>, so anyone can check how each number was reached. <a href="{e(issue)}">Report an error</a>.</p>
  <p>Updated {e(long_date(CFG['updated']))}. {status}</p>
  <p><a href="/rtm-tracker/">Are the transit agencies keeping RTM's promises? The RTM tracker</a> · <a href="/tools/">More tools from public data</a></p>
</footer>"""


BINS = [("rt-k6", "70% or more"), ("rt-k5", "65–70%"), ("rt-k4", "60–65%"), ("rt-k3", "55–60%"), ("rt-k2", "50–55%"),
        ("rt-k1", "45–50% (No)"), ("rt-k0", "Under 45% (No)"), ("rt-kx", "No votes cast"),
        ("rt-st rt-st-bart", "BART line and stations"), ("rt-st rt-st-cal", "Caltrain line and stations")]


def legend():
    return ('<ul class="rt-legend" aria-label="Map colors: share voting Yes">' +
            "".join(f'<li><span class="rt-chip {c}" aria-hidden="true"></span>{e(l)}</li>' for c, l in BINS) + "</ul>")


def county_table():
    rows = "".join(f'<tr><th scope="row">{k}</th><td>{n(C[k]["yes"])}</td><td>{n(C[k]["no"])}</td><td><strong>{f1(C[k]["pct"])}</strong></td>'
                   f'<td>{C[k]["no_major"]} of {C[k]["n"]}</td><td>{short_date(CFG["counts_as_of"][k])}</td></tr>' for k in ORDER)
    rows += (f'<tr class="rt-tot"><th scope="row">Five counties</th><td>{n(TY)}</td><td>{n(TN)}</td><td><strong>{f1(TP)}</strong></td>'
             f'<td>{sum(c["no_major"] for c in C.values())} of {sum(c["n"] for c in C.values())}</td><td></td></tr>')
    return f"""<div class="rt-table-wrap" tabindex="0" role="region" aria-label="Results by county"><table class="rt-table">
  <thead><tr><th scope="col">County</th><th scope="col">Yes</th><th scope="col">No</th><th scope="col">Yes share</th><th scope="col">Precincts voting No*</th><th scope="col">Count as of</th></tr></thead>
  <tbody>{rows}</tbody></table></div>
<p class="rt-meta">* Among precincts with at least 20 RTM votes.</p>"""


def city_table():
    allc = sorted(CITIES, key=lambda c: -c["pct"])
    rows = "".join(f'<tr{" class=rt-no" if c["pct"] < 50 else ""}><th scope="row">{e(c["name"])}<span>{e(c["county"])} County</span></th>'
                   f'<td>{n(c["yes"])}</td><td>{n(c["no"])}</td><td><strong>{f1(c["pct"])}</strong></td></tr>' for c in allc)
    return f"""<div class="rt-table-wrap" tabindex="0" role="region" aria-label="Results by city"><table class="rt-table" id="rt-cities">
  <thead><tr><th scope="col" aria-sort="none"><button type="button" data-k="0">City</button></th><th scope="col" aria-sort="none"><button type="button" data-k="1">Yes</button></th><th scope="col" aria-sort="none"><button type="button" data-k="2">No</button></th><th scope="col" aria-sort="descending"><button type="button" data-k="3">Yes share</button></th></tr></thead>
  <tbody>{rows}</tbody></table></div>"""


COUNTY_NOTES = {
    "San Francisco": (
        "Nearly every San Francisco precinct is the darkest blue. The outer Sunset, Lake Merced and parts of the southeast are a shade lighter.",
        [f"<strong>{C['San Francisco']['ge70']} of {C['San Francisco']['n']} precincts</strong> voted 70% or more Yes. San Francisco was the only county where RTM was a 1% sales tax rather than 0.5%.",
         "The softest areas were the outer Sunset, around Lake Merced, and pockets of the southeast, mostly 55–70% Yes.",
         f"Only {C['San Francisco']['no_major']} precinct with 20 or more votes had a No majority."]),
    "Alameda": (
        "Berkeley, Oakland, Emeryville, Albany and Alameda are almost entirely dark blue; the Tri-Valley and the eastern hills are orange.",
        [f"<strong>The inner East Bay drove the result:</strong> Berkeley {cp('Berkeley')}, Emeryville {cp('Emeryville')}, Albany {cp('Albany')}, Oakland {cp('Oakland')}.",
         f"<strong>The Tri-Valley split.</strong> Livermore voted No ({cp('Livermore')}), Pleasanton was almost even ({cp('Pleasanton')}), Dublin {cp('Dublin')}.",
         f"<strong>Fremont</strong> ({cp('Fremont')}) was the softest large city in the county. Precincts in its eastern hills voted No.",
         "Gray areas along the bay shore and in the hills are precincts with no registered voters (parks, industrial land, open space)."]),
    "San Mateo": (
        "Daly City, South San Francisco, East Palo Alto and Redwood City are dark blue; the hills west of 280 and around Hillsborough and Atherton are orange.",
        [f"<strong>Highest:</strong> East Palo Alto {cp('East Palo Alto')}, Daly City {cp('Daly City')}, Colma {cp('Colma')}, Brisbane {cp('Brisbane')}.",
         f"<strong>Hillsborough ({cp('Hillsborough')}) and Atherton ({cp('Atherton')}) voted No.</strong> Woodside barely passed it ({cp('Woodside')}).",
         f"The City of San Mateo ({cp('San Mateo')}) landed right around the county result."]),
    "Contra Costa": (
        "West County and the Highway 4 cities of Pittsburg and Antioch are blue; the San Ramon Valley, Clayton, Brentwood and the eastern farmland are orange.",
        [f"<strong>West County and the Highway 4 corridor voted Yes:</strong> El Cerrito {cp('El Cerrito')}, Richmond {cp('Richmond')}, San Pablo {cp('San Pablo')}, Pittsburg {cp('Pittsburg')}, Antioch {cp('Antioch')}.",
         f"<strong>The San Ramon Valley and East County voted No:</strong> Danville {cp('Danville')}, San Ramon {cp('San Ramon')}, Clayton {cp('Clayton')}, Brentwood {cp('Brentwood')}, Oakley {cp('Oakley')}.",
         f"<strong>Lamorinda voted Yes:</strong> Orinda {cp('Orinda')}, Lafayette {cp('Lafayette')}, Moraga {cp('Moraga')}. Orinda and Lafayette have BART stations.",
         f"Contra Costa had the most No-majority precincts of the five counties: {C['Contra Costa']['no_major']} of {C['Contra Costa']['n']} with at least 20 votes."]),
    "Santa Clara": (
        "Central and east San José and the northwest cities are blue; the west valley foothills and the rural south and east are orange. Precinct shapes in this county are approximate.",
        [f"<strong>Santa Clara was the closest county</strong> ({f1(C['Santa Clara']['pct'])}). San José, which cast nearly half the county's votes, came in at {cp('San Jose')}.",
         f"<strong>The northwest cities were strongest:</strong> Mountain View {cp('Mountain View')}, Palo Alto {cp('Palo Alto')}, Sunnyvale {cp('Sunnyvale')}.",
         f"<strong>The west valley voted No:</strong> Monte Sereno {cp('Monte Sereno')}, Saratoga {cp('Saratoga')}, Los Altos Hills {cp('Los Altos Hills')}, Cupertino {cp('Cupertino')}, Los Gatos {cp('Los Gatos')}. Morgan Hill was also just under half ({cp('Morgan Hill')}).",
         f"<strong>Precinct shapes here are approximate.</strong> Vote totals are exact, but the county doesn't publish which base precincts make up each of its 708 consolidated precincts, so their outlines were rebuilt. <a href=\"{BASE}methodology/#santa-clara\">How</a>."]),
}


def figure(key, alt):
    return (f'<figure class="rt-fig"><a href="{BASE}maps/{MAPFILES[key]}"><img src="{BASE}maps/{MAPFILES[key]}?v={VER}" alt="{e(alt)}" loading="lazy"></a></figure>')


def county_section(k):
    alt, bullets = COUNTY_NOTES[k]
    c = C[k]
    return f"""<section class="rt-county" id="{k.lower().replace(' ', '-')}" aria-labelledby="h-{k.lower().replace(' ', '-')}">
  <h3 id="h-{k.lower().replace(' ', '-')}">{k} County <span>{f1(c['pct'])} Yes · {n(c['yes'])} – {n(c['no'])}</span></h3>
  {figure(k, f"Map of {k} County precincts shaded by RTM Yes share. {alt}")}
  <ul class="rt-points">{''.join(f'<li>{b}</li>' for b in bullets)}</ul>
</section>"""


def index_page():
    big = sorted([c for c in INC if c["yes"] + c["no"] >= 25000], key=lambda c: -c["pct"])
    uninc = sorted([c for c in CITIES if c.get("uninc")], key=lambda c: -c["pct"])
    opts = "".join(f'<option value="{k}">{k} ({f1(C[k]["pct"])})</option>' for k in ORDER)
    title = "How the Bay Area voted on Measure RTM"
    # Shown beside the preview image in Slack, Bluesky and iMessage cards, so it carries the hook; the image carries no text.
    desc = (f"Find your neighborhood on a map of every precinct in San Francisco, San Mateo, Santa Clara, Alameda and "
            f"Contra Costa counties. Measure RTM passed with {f1(TP)} Yes.")
    return head(title, desc, BASE, ("map.js", "table.js")) + f"""
<article class="rt">
  <span class="rt-eyebrow">Nov 3, 2026 · {e(COUNT_LINE)}</span>
  <h1>{e(title)}</h1>
  <p class="rt-lede">It passed with <strong>{f1(TP)}</strong> Yes. Tap your neighborhood to see how it voted.</p>

  <div class="rt-controls">
    <div class="rt-seg" role="group" aria-label="Show"><button type="button" class="rt-btn rt-btn-2" id="rt-show-p" aria-pressed="true">Precincts</button><button type="button" class="rt-btn rt-btn-2" id="rt-show-c" aria-pressed="false">Cities</button></div>
    <label class="rt-select"><span class="rt-vh">Zoom to</span><select id="rt-county"><option value="all">All five counties ({f1(TP)})</option>{opts}</select></label>
  </div>
  <div id="rt-map" class="rt-map" role="region" aria-label="Map of RTM results by precinct" data-precincts="{BASE}data/precincts.json?v={VER}" data-cities="{BASE}data/cities.json?v={VER}" data-counties="{BASE}data/counties.json?v={VER}" data-stations="{BASE}data/stations.json?v={VER}" data-lines="{BASE}data/lines.json?v={VER}"></div>
  <div id="rt-info" class="rt-info" role="status" aria-live="polite"><span class="rt-meta">Tap a precinct to see its results.</span></div>
  {legend()}
  <p class="rt-meta">Santa Clara precinct shapes are approximate (<a href="{BASE}methodology/#santa-clara">why</a>). BART and Caltrain lines and stations from OpenStreetMap.</p>

  <h2 id="counties">By county</h2>
  <p>Measure RTM won a majority in all five counties, {n(TY)} Yes to {n(TN)} No. San Francisco gave it the most support ({f1(C['San Francisco']['pct'])}); Santa Clara the least ({f1(C['Santa Clara']['pct'])}). {len(INC) - len(NO_CITIES)} of {len(INC)} cities voted Yes.</p>
  {county_table()}

  <h2 id="region">The region at a glance</h2>
  {figure("region_precincts", "Map of all precincts in the five counties shaded by RTM Yes share. Dark blue along the bay from San Francisco and Berkeley/Oakland through the Peninsula; orange in the Tri-Valley, the San Ramon Valley, east Contra Costa, the west Santa Clara Valley foothills and rural south and east Santa Clara County.")}
  <ul class="rt-points">
    <li><strong>Support was strongest in the urban core along the bay.</strong> San Francisco, Berkeley, Oakland and West Contra Costa make up the region's largest dark-blue area. The Peninsula and northern Santa Clara County ran a shade lighter.</li>
    <li><strong>No majorities clustered in the outer suburbs:</strong> the Tri-Valley and San Ramon Valley, east Contra Costa, the west Santa Clara Valley foothills, and rural south and east Santa Clara County.</li>
    <li>Large one-color areas in the hills and the rural east and south are big precincts with few voters. They take up a lot of the map but cast few votes.</li>
  </ul>
  {figure("region_cities", f"Map of the {len(INC)} cities in the five counties shaded by RTM Yes share. Berkeley, Oakland, San Francisco, Emeryville and Albany darkest; Livermore, San Ramon, Danville, Brentwood, Clayton, Saratoga, Cupertino and Los Gatos orange. Unincorporated areas hatched.")}
  <ul class="rt-points">
    <li><strong>Highest:</strong> {clist(INC_SORTED[:6])}.</li>
    <li><strong>{len(NO_CITIES)} of {len(INC)} cities voted No:</strong> {clist(NO_CITIES)}.</li>
    <li><strong>Largest cities (25,000+ RTM votes):</strong> {clist(big)}.</li>
    <li>Unincorporated areas (hatched), by county: {', '.join(f"{e(c['county'])} {f1(c['pct'])}" for c in uninc)}.</li>
  </ul>

  <h2 id="by-county-maps">County maps</h2>
  {''.join(county_section(k) for k in ORDER)}

  <h2 id="cities">Every city</h2>
  <p class="rt-meta">Cities that voted No are marked. Click a column to sort.</p>
  {city_table()}

  {small_print()}
</article>
""" + FOOT


def methodology_page():
    title = "How the RTM results map was made"
    desc = "Sources and methods behind the five-county Measure RTM precinct map."
    sc = C["Santa Clara"]
    return head(title, desc, BASE + "methodology/") + f"""
<article class="rt">
  <span class="rt-eyebrow"><a href="{BASE}">How the Bay Area voted on Measure RTM</a></span>
  <h1>{e(title)}</h1>
  <h2>Results</h2>
  <p>Yes share is Yes ÷ (Yes + No). Blank ballots are left out. Every county's total here matches its own results file.</p>
  <ul class="rt-points">
    <li><strong>San Mateo:</strong> the Assessor-County Clerk-Recorder's precinct results file (Nov 23).</li>
    <li><strong>San Francisco:</strong> the Department of Elections Statement of Vote, <code>results/20261103/data/20261123/sov.xlsx</code> (Nov 23).</li>
    <li><strong>Alameda:</strong> the Registrar of Voters' election-map results feed (Nov 25).</li>
    <li><strong>Contra Costa:</strong> the county's Clarity results site, election 127405 (Nov 25).</li>
    <li><strong>Santa Clara:</strong> the county's Clarity precinct detail export (Nov 25).</li>
  </ul>
  <h2>Precinct shapes</h2>
  <ul class="rt-points">
    <li><strong>Alameda:</strong> the Registrar's “Consolidated Precincts – November 3, 2026” layer: 627 precincts, matching the results one-to-one.</li>
    <li><strong>Contra Costa:</strong> the Elections Division's precinct layer. It has all 951 precincts with votes, plus 243 with no registered voters.</li>
    <li><strong>San Francisco:</strong> the Statewide Database's June 2026 precincts, which use the same 2022 precinct lines as November.</li>
    <li><strong>San Mateo:</strong> the county GIS precincts, merged according to the county's published list of November 2026 precinct consolidations.</li>
  </ul>
  <h3 id="santa-clara">Santa Clara (approximate)</h3>
  <p>Santa Clara's results name 708 consolidated precincts. Each takes the ID of one of the 3,011 base precincts in the Statewide Database's June 2026 layer, but the county's list of which base precincts were merged into each one couldn't be found. Each consolidated precinct was rebuilt by starting from its named base precinct and adding neighboring base precincts in the same city until its June 2026 registration matched the precinct's November registered-voter count.</p>
  <p>About half the rebuilt precincts are within 10% of their actual registration. Roughly 8% of registered voters may be in the wrong neighboring precinct. Santa Clara's county and city totals don't depend on these shapes ({f1(sc['pct'])} Yes, {n(sc['yes'])} – {n(sc['no'])}). Its precinct boundaries should be treated as approximate. If the county's consolidation list becomes available, the shapes will be replaced.</p>
  <h2>Cities and water</h2>
  <p>Cities are Census TIGER 2024 incorporated places. Each precinct is assigned to the city covering most of its land, so a city's total can include a few votes from just outside its limits and miss a few from inside. San Mateo County's city totals match the county's own city-level results. San Francisco Bay, the Pacific and larger reservoirs are removed using Census cartographic county outlines and TIGER water polygons.</p>
  <h2>Rail lines and stations</h2>
  <p>BART and Caltrain lines and stations come from OpenStreetMap (© OpenStreetMap contributors), downloaded November 28, 2026: 50 BART and 28 Caltrain stations, and the track of each system's routes.</p>
  <h2>Map tiles</h2>
  <p>The interactive map's basemap comes from <a href="https://openfreemap.org">OpenFreeMap</a>, © OpenStreetMap contributors.</p>
  {small_print()}
</article>
""" + FOOT


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev", action="store_true")
    a = ap.parse_args()
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(SITE / "static", OUT / "static")
    (OUT / "data").mkdir(parents=True)
    for k in ("precincts", "cities", "counties"):
        shutil.copy(BUILD / f"{k}.geojson", OUT / "data" / f"{k}.json")
    shutil.copy(BUILD / "stations.geojson", OUT / "data" / "stations.json")  # made by pipeline/render.py
    shutil.copy(BUILD / "lines.geojson", OUT / "data" / "lines.json")
    (OUT / "maps").mkdir()
    for f in MAPFILES.values():
        shutil.copy(BUILD / f, OUT / "maps" / f)
    write(OUT / "index.html", index_page())
    write(OUT / "methodology" / "index.html", methodology_page())
    if a.dev:
        blog = ROOT.parent / "maxmautner" / "_site" / "index.html"
        m = re.search(r"<style>(.*?)</style>", blog.read_text(), re.S) if blog.exists() else None
        if m:
            write(DIST / CFG["site_css"].lstrip("/"), m.group(1))
        else:
            print("no built blog found for --dev stylesheet", file=sys.stderr)
    print(f"built index and methodology into {OUT} (version {VER})", file=sys.stderr)


if __name__ == "__main__":
    main()

// Interactive precinct map. The county and city tables are the primary content; the map lets readers find their own precinct.
(function () {
  const el = document.getElementById("rt-map");
  const info = document.getElementById("rt-info");
  if (!el) return;
  const BINS = [[70, "--k6"], [65, "--k5"], [60, "--k4"], [55, "--k3"], [50, "--k2"], [45, "--k1"], [0, "--k0"]];
  // The site's tokens are oklch(); MapLibre needs plain rgb, so resolve every token through a 1px canvas.
  const px = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
  const cssVar = (name) => {
    px.clearRect(0, 0, 1, 1);
    px.fillStyle = "#000";
    px.fillStyle = getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#888";
    px.fillRect(0, 0, 1, 1);
    const [r, g, b] = px.getImageData(0, 0, 1, 1).data;
    return `rgb(${r}, ${g}, ${b})`;
  };
  const fmt = (v) => v.toLocaleString("en-US");
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const isLight = () => document.documentElement.dataset.theme === "light";
  const styleUrl = () => `https://tiles.openfreemap.org/styles/${isLight() ? "positron" : "dark"}`;
  // Yes share -> bin color, computed in the style from the y/n properties
  const pctExpr = ["/", ["*", 100, ["get", "y"]], ["max", 1, ["+", ["get", "y"], ["get", "n"]]]];
  const fillColor = () => ["case", ["==", ["+", ["get", "y"], ["get", "n"]], 0], cssVar("--kx"),
    ["step", pctExpr, cssVar("--k0"), 45, cssVar("--k1"), 50, cssVar("--k2"), 55, cssVar("--k3"), 60, cssVar("--k4"), 65, cssVar("--k5"), 70, cssVar("--k6")]];

  function show(p, kind) {
    if (!p) { info.innerHTML = `<span class="rt-meta">Tap a ${kind === "city" ? "city" : "precinct"} to see its results.</span>`; return; }
    const t = p.y + p.n, pc = t ? (100 * p.y) / t : null;
    const place = kind === "city" ? `${esc(p.c)} County` : `${esc(p.t === "Unincorporated" ? "Unincorporated " + p.c : p.t)} · ${esc(p.c)} County`;
    const name = kind === "city" ? esc(p.name) : `Precinct ${esc(p.id)}`;
    info.innerHTML = `<strong>${name}</strong> <span class="rt-meta">${place}</span>` +
      (t ? `<div><span class="rt-pct">${pc.toFixed(1)}% Yes</span> <span class="rt-meta">Yes ${fmt(p.y)} · No ${fmt(p.n)}</span></div>
            <div class="rt-bar" aria-hidden="true"><i style="width:${pc}%"></i></div>` : `<div class="rt-meta">No votes cast</div>`) +
      (p.m ? `<div class="rt-meta">Approximate shape, rebuilt from ${p.m} base precincts.</div>` : "");
  }

  const get = (u) => fetch(u).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); });
  const css = document.createElement("link");
  css.rel = "stylesheet";
  css.href = "https://cdnjs.cloudflare.com/ajax/libs/maplibre-gl/4.7.1/maplibre-gl.min.css";
  document.head.append(css);
  const js = document.createElement("script");
  js.src = "https://cdnjs.cloudflare.com/ajax/libs/maplibre-gl/4.7.1/maplibre-gl.min.js";
  const fail = () => { el.innerHTML = '<p class="rt-meta" style="padding:12px">The map didn\'t load. County and city results are listed below.</p>'; };
  js.onerror = fail;
  js.onload = () => Promise.all([get(el.dataset.precincts), get(el.dataset.cities), get(el.dataset.counties), get(el.dataset.stations), get(el.dataset.lines)]).then(([P, CI, CO, ST, LN]) => {
    let bbox = [180, 90, -180, -90];
    const walk = (c) => typeof c[0] === "number" ? (bbox = [Math.min(bbox[0], c[0]), Math.min(bbox[1], c[1]), Math.max(bbox[2], c[0]), Math.max(bbox[3], c[1])]) : c.forEach(walk);
    CO.features.forEach((f) => walk(f.geometry.coordinates));
    const all = [[bbox[0], bbox[1]], [bbox[2], bbox[3]]];
    const countyBounds = {};
    CO.features.forEach((f) => { const keep = bbox; bbox = [180, 90, -180, -90]; walk(f.geometry.coordinates); countyBounds[f.properties.name] = [[bbox[0], bbox[1]], [bbox[2], bbox[3]]]; bbox = keep; });

    const m = new maplibregl.Map({
      container: el, style: styleUrl(), bounds: all, fitBoundsOptions: { padding: 16 },
      attributionControl: { compact: true }, cooperativeGestures: true, dragRotate: false, pitchWithRotate: false, maxZoom: 16,
    });
    if (new URLSearchParams(location.search).has("debug")) window.__rtmap = m;
    m.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    // "show my location": the browser asks first; the position stays in the browser
    m.addControl(new maplibregl.GeolocateControl({ positionOptions: { enableHighAccuracy: false }, fitBoundsOptions: { maxZoom: 14 } }), "top-right");
    let layer = "p", hovered = null;

    const add = () => {
      // draw above every basemap fill and road, below the labels that come after them
      const ls = m.getStyle().layers;
      let lastShape = -1;
      ls.forEach((l, i) => { if (l.type !== "symbol") lastShape = i; });
      const firstLabel = (ls[lastShape + 1] || {}).id;
      m.addSource("p", { type: "geojson", data: P, generateId: true });
      m.addSource("c", { type: "geojson", data: CI, generateId: true });
      m.addSource("co", { type: "geojson", data: CO });
      for (const id of ["p", "c"]) {
        const vis = id === layer ? "visible" : "none";
        m.addLayer({ id: id + "-fill", type: "fill", source: id, layout: { visibility: vis },
          paint: { "fill-color": fillColor(),
                   // solid at region scale; lighter at neighborhood scale so the streets underneath show through
                   "fill-opacity": ["interpolate", ["linear"], ["zoom"], 10, ["case", ["boolean", ["feature-state", "hover"], false], 0.95, 0.82],
                                    13, ["case", ["boolean", ["feature-state", "hover"], false], 0.75, 0.5]] } }, firstLabel);
        m.addLayer({ id: id + "-line", type: "line", source: id, layout: { visibility: vis },
          paint: { "line-color": isLight() ? "#26313b" : "#0d1013", "line-opacity": 0.45,
                   "line-width": ["case", ["boolean", ["feature-state", "hover"], false], 2.5, id === "p" ? 0.4 : 0.8] } }, firstLabel);
      }
      m.addLayer({ id: "co-line", type: "line", source: "co", paint: { "line-color": cssVar("--text"), "line-width": 2, "line-opacity": 0.85 } }, firstLabel);
      // BART and Caltrain lines and stations, on top of everything (station labels from zoom 10.5)
      const sysColor = ["match", ["get", "sys"], "BART", cssVar("--st-bart"), cssVar("--st-cal")];
      m.addSource("ln", { type: "geojson", data: LN });
      m.addLayer({ id: "ln-casing", type: "line", source: "ln", layout: { "line-join": "round", "line-cap": "round" },
        paint: { "line-color": cssVar("--bg"), "line-width": ["interpolate", ["linear"], ["zoom"], 8, 2.5, 13, 5.5], "line-opacity": 0.8 } });
      m.addLayer({ id: "ln", type: "line", source: "ln", layout: { "line-join": "round", "line-cap": "round" },
        paint: { "line-color": sysColor, "line-width": ["interpolate", ["linear"], ["zoom"], 8, 1.2, 13, 3] } });
      m.addSource("st", { type: "geojson", data: ST });
      m.addLayer({ id: "st-dot", type: "circle", source: "st", paint: {
        "circle-radius": ["interpolate", ["linear"], ["zoom"], 8, 2.5, 12, 5, 15, 7],
        "circle-color": "#ffffff", "circle-stroke-color": sysColor,
        "circle-stroke-width": ["interpolate", ["linear"], ["zoom"], 8, 1.5, 12, 2.5] } });
      m.addLayer({ id: "st-label", type: "symbol", source: "st", minzoom: 10.5, layout: {
        "text-field": ["get", "name"], "text-font": ["Noto Sans Regular"], "text-size": 12,
        "text-offset": [0, 0.9], "text-anchor": "top", "text-optional": true },
        paint: { "text-color": cssVar("--text"), "text-halo-color": cssVar("--bg"), "text-halo-width": 1.6 } });
    };
    m.on("load", add);
    // theme toggle: swap the basemap and re-add the data layers
    new MutationObserver(() => { m.setStyle(styleUrl()); m.once("styledata", () => { if (!m.getSource("p")) add(); }); })
      .observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });

    const kind = () => (layer === "p" ? "precinct" : "city");
    const setHover = (f) => {
      if (hovered !== null) m.setFeatureState({ source: layer, id: hovered }, { hover: false });
      hovered = f ? f.id : null;
      if (f) m.setFeatureState({ source: layer, id: f.id }, { hover: true });
    };
    for (const id of ["p", "c"]) {
      m.on("mousemove", id + "-fill", (ev) => { const f = ev.features[0]; m.getCanvas().style.cursor = "pointer"; setHover(f); show(f.properties, kind()); });
      m.on("mouseleave", id + "-fill", () => { m.getCanvas().style.cursor = ""; setHover(null); });
      m.on("click", id + "-fill", (ev) => { const f = ev.features[0]; setHover(f); show(f.properties, kind()); });
    }
    const btnP = document.getElementById("rt-show-p"), btnC = document.getElementById("rt-show-c");
    const switchTo = (to) => {
      setHover(null); layer = to;
      for (const id of ["p", "c"]) for (const s of ["-fill", "-line"]) m.setLayoutProperty(id + s, "visibility", id === to ? "visible" : "none");
      btnP.setAttribute("aria-pressed", String(to === "p")); btnC.setAttribute("aria-pressed", String(to === "c"));
      show(null, kind());
    };
    btnP.addEventListener("click", () => switchTo("p"));
    btnC.addEventListener("click", () => switchTo("c"));
    const sel = document.getElementById("rt-county");
    if (sel) sel.addEventListener("change", () => {
      m.fitBounds(sel.value === "all" ? all : countyBounds[sel.value], { padding: 16 });
      if (window.rtTrack) window.rtTrack("county_zoom_selected", { county: sel.value });
    });
  }).catch(fail);
  document.head.append(js);
})();

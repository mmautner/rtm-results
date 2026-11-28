// Google Analytics events for the RTM results pages. Same safe-call pattern as maxmautner.com's trackEvent; every event
// is prefixed rtm_ so it can be filtered from the blog's events in the shared property.
(function () {
  function track(name, params) {
    if (typeof gtag === "function") gtag("event", "rtm_" + name, params || {});
  }
  window.rtTrack = track;

  document.addEventListener("click", (ev) => {
    const el = ev.target.closest("a, button");
    if (!el) return;
    if (el.dataset.county) { track("county_zoom_clicked", { county: el.dataset.county }); return; }
    if (el.id === "rt-show-p" || el.id === "rt-show-c") { track("layer_switched", { layer: el.id === "rt-show-p" ? "precincts" : "cities" }); return; }
    if (el.closest(".rt-fig")) { track("static_map_opened", { map: (el.getAttribute("href") || "").split("/").pop() }); return; }
    if (el.tagName !== "A") return;
    // links that leave maxmautner.com: county election offices, GitHub
    try {
      const u = new URL(el.getAttribute("href") || "", location.href);
      if (u.protocol.startsWith("http") && u.hostname !== location.hostname)
        track("outbound_clicked", { link_url: u.href, link_text: el.textContent.trim().slice(0, 100) });
    } catch (e) { /* not a URL */ }
  });
})();

// Sortable city table: click a column header to sort; click again to reverse.
(function () {
  const t = document.getElementById("rt-cities");
  if (!t) return;
  const body = t.tBodies[0];
  const val = (row, k) => {
    const cell = row.children[k];
    if (k === 0) return cell.firstChild.textContent.trim().toLowerCase();
    return parseFloat(cell.textContent.replace(/[^0-9.]/g, "")) || 0;
  };
  t.querySelectorAll("thead button").forEach((b) => b.addEventListener("click", () => {
    const k = +b.dataset.k, th = b.parentElement;
    const dir = th.getAttribute("aria-sort") === "descending" ? "ascending" : (th.getAttribute("aria-sort") === "ascending" ? "descending" : (k === 0 ? "ascending" : "descending"));
    t.querySelectorAll("thead th").forEach((h) => h.setAttribute("aria-sort", "none"));
    th.setAttribute("aria-sort", dir);
    const rows = [...body.rows].sort((a, c) => { const x = val(a, k), y = val(c, k); return (x < y ? -1 : x > y ? 1 : 0) * (dir === "ascending" ? 1 : -1); });
    rows.forEach((r) => body.append(r));
  }));
})();

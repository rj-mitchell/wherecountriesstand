// Where Countries Stand: the Use it page (use-it.html). Fills in the record's coverage, as of today, from /api/meta;
// without JavaScript the page says where each source starts.
"use strict";

function fmtDate(iso) {
  const d = new Date(`${iso.slice(0, 10)}T00:00:00Z`);
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
}

document.addEventListener("DOMContentLoaded", async () => {
  try {
    const meta = await fetch("/api/meta").then((r) => r.json());
    const c = meta.coverage || {};
    const rows = document.querySelectorAll("#coverage dd");
    // in the order of the page's list, which is the home page's (app.py's COVERAGE_LABELS)
    [c.gd, c.ga, c.sc, c.votes, c.council_votes].forEach((x, i) => {
      if (x && x.from && x.to && rows[i]) rows[i].textContent = `${x.from.slice(0, 4)} to ${fmtDate(x.to)}`;
    });
  } catch (e) { /* the starting years stay */ }
});

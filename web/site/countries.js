// Where Countries Stand: the filter box on the countries' index (/countries). Without a script the box stays
// hidden and every list is shown whole. With it, typing narrows the A to Z list, the lists by region, the former
// Member States and the others named in the records to the places whose name, or another name the record uses for
// them (data-also, from data_static/aliases.csv), contains what is typed. A region with no match is hidden, with its
// link at the top, and "By region" with them when nothing matches, so the page never shows a place the line under the
// box says does not match (the owner, 6 December 2026; decision 54). A place is counted once, though it is listed
// under its region too.
"use strict";

// lower case, without accents or punctuation: "Türkiye" and "turkiye", "Côte d’Ivoire" and "cote d ivoire" alike
function plain(text) {
  return text.normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
}

document.addEventListener("DOMContentLoaded", () => {
  const box = document.getElementById("country-filter");
  const field = document.getElementById("country-q");
  const hint = document.getElementById("country-filter-hint");
  if (!box || !field || !hint) return;
  const first = hint.textContent;
  const items = [...document.querySelectorAll("ul[data-filtered] > li")].map((li) => ({
    li, words: plain(`${li.querySelector("a")?.textContent || ""}; ${li.dataset.also || ""}`),
    counted: li.parentElement.dataset.filtered !== "region",
  }));
  const regions = [...document.querySelectorAll(".country-region")].map((region) => ({
    region, places: [...region.querySelectorAll("li")],
    jump: document.querySelector(`.country-jump a[href="#${region.querySelector("h3")?.id}"]`)?.parentElement,
  }));
  const byRegion = document.getElementById("country-regions");
  box.hidden = false;
  let timer = null;
  field.addEventListener("input", () => {
    clearTimeout(timer);
    // the count is said once typing pauses, so a screen reader is not given one for every letter
    timer = setTimeout(() => {
      const q = plain(field.value);
      let shown = 0;
      for (const { li, words, counted } of items) {
        const match = !q || ` ${words}`.includes(` ${q}`);
        li.hidden = !match;
        if (match && counted) shown += 1;
      }
      let regionsShown = 0;
      for (const { region, places, jump } of regions) {
        const any = places.some((li) => !li.hidden);
        region.hidden = !any;
        if (jump) jump.hidden = !any;
        if (any) regionsShown += 1;
      }
      if (byRegion) byRegion.hidden = regions.length > 0 && regionsShown === 0;
      hint.textContent = !q ? first
        : shown === 0 ? "No place with a page matches. Places with no page of their own are listed at the end."
          : `${shown} ${shown === 1 ? "place matches" : "places match"}.`;
    }, 250);
  });
});

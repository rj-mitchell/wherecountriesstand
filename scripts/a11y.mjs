// Accessibility check for CI (adapted from Where MPs Stand's scripts/a11y.mjs): loads every page of the site in
// Chromium, light and dark, at desktop and phone widths, and fails on any serious or critical WCAG 2.2 AA problem
// that axe finds, or a page that scrolls sideways. Usage: node scripts/a11y.mjs http://localhost:8000
// (with playwright and axe-core installed where Node can find them; see .github/workflows/ci.yml).
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { join } from "node:path";
import { chromium } from "playwright";

// resolved from the folder it is run in, where CI installs the two packages
const require = createRequire(join(process.cwd(), "noop.js"));
const axe = readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const base = process.argv[2] ?? "http://localhost:8000";
// the corrections page twice: with the report's fields, and with the statement's (the right of reply, decision 16)
// and a saved briefing, made up here (the site runs with no data), as the server shows it (after the display rule for
// quotations), with each kind of mark: a record quotation found word for word, one shown as its source's by the display
// rule ("beside"), a sentence with no source, one whose only citation failed the check against its source (so was
// removed), a quotation not found word for word, and a judgemental word. Each is checked for contrast like everything
// else, and that it is marked, in words as well as by its look (family/BRIEFINGS.md). The record beside the briefing is
// checked on a computer, and the bottom sheet on a phone: open, focused, closed with Escape, focus back on its chip.
// It offers the same question on Where MPs Stand, with that site's spine; a saved "No records found" and a saved
// briefing that failed offer nothing (decision 24). The same briefing is checked again as a topic's (below).
// Last, the home page's question box is checked with briefings on (decision 33): its three choices, at 360px too,
// and with it the header's menu (decision 34): five links on one line, Votes added by the owner on 4 December 2026 on
// condition that it fits on one line at 360px.
const SAMPLE = "a11ysample";
const NO_RECORDS = "a11ynorecords";
const FAILED = "a11yfailed";
const pages = ["/", "/about", "/methodology", "/glossary", "/corrections",
  "/corrections?kind=statement", "/named", "/small-print", "/privacy",
  "/use-it", "/status", "/data", "/no-such-page", `/b/${SAMPLE}`, `/b/${NO_RECORDS}`, `/b/${FAILED}`, "/votes"];
// The pages written from the record's votes (decision 26): the index, and the first session and the first vote it
// links to. CI starts the site with a small made-up votes file (scripts/sample_votes.py); a site with real votes
// is checked on its own. A site with no votes fails here, as its vote pages would go unchecked.
const votesIndex = await fetch(`${base}/votes`).then((r) => r.text());
const sessionPage = votesIndex.match(/href="(\/votes\/session-[a-z0-9-]+)"/)?.[1];
const votePage = votesIndex.match(/href="(\/votes\/(?!session-)[a-z0-9-]+)"/)?.[1];
if (!sessionPage || !votePage) {
  console.log("The site has no vote pages to check: start it with a votes file (python scripts/sample_votes.py <data folder>)");
  process.exit(1);
}
pages.push(sessionPage, votePage);
// A search of the votes’ titles (decision 56), with votes found (CI’s sample votes) and with none
pages.push("/votes?q=sample+resolution", "/votes?q=zzzz");
// An Assembly vote with explanations of vote (decision 31): CI's sample gives the first of its two votes two.
const explainedVote = votesIndex.includes('href="/votes/a-res-80-901"') ? "/votes/a-res-80-901" : null;
if (explainedVote && explainedVote !== votePage) pages.push(explainedVote);
// A resolution adopted without a vote (decision 57, N4): CI's sample gives one, with the first vote's title.
if (votesIndex.includes("adopted without a vote")) pages.push("/votes/a-res-80-903");
// The Security Council's votes (decision 30): the index, its first year, a resolution's page and a vetoed draft's.
// CI writes three made-up Council votes with the Assembly's (scripts/sample_votes.py).
const councilIndex = await fetch(`${base}/security-council-votes`).then((r) => r.text());
const councilYear = councilIndex.match(/href="(\/security-council-votes\/\d{4})"/)?.[1];
const councilVote = councilIndex.match(/href="(\/votes\/s-res-[a-z0-9-]+)"/)?.[1];
const notAdopted = councilIndex.slice(councilIndex.indexOf('id="not-adopted"'));
const councilDraft = notAdopted.match(/href="(\/votes\/s-(?!res-)[a-z0-9-]+)"/)?.[1];
if (!councilYear || !councilVote || !councilDraft) {
  console.log("The site has no Security Council vote pages to check: start it with them (python scripts/sample_votes.py <data folder>)");
  process.exit(1);
}
pages.push("/security-council-votes", councilYear, councilVote, councilDraft);
// The topic briefings (decision 27): the index and the first topic it links to. CI writes the same made-up briefing
// as the sample below into the site's data as a topic's (scripts/sample_topic.py), so its page is written by the
// server, then shown again by its script: every mark is checked on it as on the saved briefing, and in the page's own
// HTML, with no script, as a search engine reads it.
const topicsIndex = await fetch(`${base}/topics`).then((r) => r.text());
const topicPage = topicsIndex.match(/href="(\/topics\/[a-z0-9-]+)"/)?.[1];
if (!topicPage) {
  console.log("The site has no topic briefing to check: write one (python scripts/sample_topic.py <data folder>)");
  process.exit(1);
}
pages.push("/topics", topicPage);
// The country pages (decision 29): the index, a Member State with votes (and a topic that cites it), its list of
// votes, China (with its section for the Republic of China's seat), an observer State of each kind, a former Member
// State and Kosovo. Each is written on the server; the country's page is checked for one heading of the first rank,
// its form to the home page and only breadcrumbs as structured data.
const countryPage = "/countries/ken";
pages.push("/countries", countryPage, "/countries/ken/votes", "/countries/chn", "/countries/pse",
  "/countries/vat", "/countries/sun", "/countries/xkx",
  // with their votes in the Security Council (decision 30): a permanent member, and an elected member's full list
  "/countries/usa", "/countries/dza/security-council-votes");
const CHECKED = "adaptation finance must reach the most vulnerable";
const BESIDE = "climate finance is far too slow";
const UNSUPPORTED = "Most delegations agreed.";
const INVALID = "Kenya called for a fund in 2019.";
const MISQUOTE = "we will never accept this";
const LOADED = "regime";
const lead = `Several States spoke of slow finance, as when Kenya said it was "${BESIDE}"`;
const source = { n: 1, kind: "record", title: "Mr. Kimani (Kenya)", url: "https://undocs.org/en/S/PV.9999",
  record_id: "sc:S/PV.9999:0003", date: "2026-03-12", date_precision: "day", body: "Security Council",
  meeting: "9999th meeting", symbol: "S/PV.9999", agenda: "Maintenance of international peace and security",
  speaker_name: "Mr. Kimani", country_code: "KEN", country_name: "Kenya", entity_kind: "member_state",
  group: "African States", text: `I thank the President. In our view ${CHECKED}, and ${BESIDE} for the small island ` +
    "States and the least developed countries. We call for a fund that answers to them." };
const sample = {
  question: "What has Kenya said about climate finance?", at: "2026-11-13T12:00:00Z", options: { mode: "summary" },
  events: [
    { type: "plan", plan: { question: "What has Kenya said about climate finance?", interpretation: "Kenya on climate finance.",
      filters: { sources: ["sc"], date_from: "2016-01-01", countries: ["KEN"], groups: [] } }, usage: null },
    { type: "sources", sources: [source], candidates: 1, semantic: false,
      evidence: { records: 1, countries: 1, meetings: 1, date_from: "2026-03-12", date_to: "2026-03-12", votes: 0 } },
    { type: "final", briefing_id: SAMPLE, answer: {
    segments: [
      { text: `Kenya said "${CHECKED}"`, sources: [1], cited: [], status: "cited" },
      { text: ". ", sources: [], cited: [], status: "connective" },
      { text: lead.slice(0, lead.indexOf('"')), sources: [], cited: [], status: "unsupported" },
      { text: `"${BESIDE}"`, sources: [1], cited: [], status: "cited", beside: true },
      { text: " in March 2026", sources: [1], cited: [], status: "cited" },
      { text: ". ", sources: [], cited: [], status: "connective" },
      { text: UNSUPPORTED, sources: [], cited: [], status: "unsupported" },
      { text: " ", sources: [], cited: [], status: "connective" },
      { text: INVALID, sources: [], cited: [], status: "invalid" },
      { text: ` It said "${MISQUOTE}" of the proposal`, sources: [1], cited: [], status: "cited",
        misquotes: [{ start: 9, end: 36, text: MISQUOTE }] },
      { text: ".", sources: [], cited: [], status: "connective" },
      { text: ` The ${LOADED} said so.`, sources: [], cited: [], status: "unsupported",
        loaded: [{ start: 5, end: 5 + LOADED.length, word: LOADED }] },
    ],
    no_records: false, citations_total: 4, citations_invalid: 1, grounded_ratio: 0.6, unsupported_segments: 3,
    loaded_words: 1, quotes_total: 3, quotes_unverified: 1 } }],
};
const MPS_LINK = `https://wherempsstand.com/?q=${encodeURIComponent(sample.question)}`;
const noRecords = {
  question: "What has Kenya said about cricket?", at: "2026-11-13T12:00:00Z", options: { mode: "summary" },
  events: [{ type: "final", briefing_id: NO_RECORDS, answer: {
    segments: [{ text: "No records found. The archive contains no records matching this question and these filters.",
      sources: [], cited: [], status: "connective" }],
    markdown: "No records found.", no_records: true, citations_total: 0, citations_invalid: 0, grounded_ratio: 1.0,
    unsupported_segments: 0 } }],
};
const failed = {
  question: "What has Kenya said about debt relief?", at: "2026-11-13T12:00:00Z", options: { mode: "summary" },
  events: [{ type: "error", message: "The briefing could not be written. Please try again later." }],
};
const saved = { [SAMPLE]: sample, [NO_RECORDS]: noRecords, [FAILED]: failed };

const browser = await chromium.launch();
let failures = 0;
{
  // the topic's page as the server wrote it, before any script: the whole briefing, indexed
  const raw = await fetch(base + topicPage).then((r) => r.text());
  const missing = [
    !raw.includes('<section class="wts-check"') && "no check strip",
    !raw.includes('<button type="button" class="wts-chip"') && "no source chips",
    !raw.includes('class="wts-quote wts-quote--checked"') && "no record quotation",
    !raw.includes('class="wts-nosource"') && "no mark for text with no source",
    !raw.includes('id="check-details"') && "no check details",
    !raw.includes('<li class="wts-source"') && "no sources",
    raw.includes('name="robots" content="noindex"') && "it is kept out of search engines",
  ].filter(Boolean);
  for (const m of missing) {
    failures++;
    console.log(`${topicPage} as the server writes it: ${m}`);
  }
}
for (const scheme of ["light", "dark"]) {
  for (const width of [1280, 390]) {
    // the site's content security policy is set by the front door, not the app, so there is none to bypass here
    const ctx = await browser.newContext({ viewport: { width, height: 1000 }, colorScheme: scheme });
    for (const [id, body] of Object.entries(saved)) {
      await ctx.route(`**/api/briefings/${id}`, (route) =>
        route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) }));
    }
    const page = await ctx.newPage();
    for (const path of pages) {
      await page.goto(base + path, { waitUntil: "networkidle" }).catch(() => {});
      await page.addScriptTag({ content: axe });
      const result = await page.evaluate(async () =>
        window.axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } }));
      for (const v of result.violations.filter((v) => v.impact === "serious" || v.impact === "critical")) {
        failures++;
        console.log(`${scheme} ${width}px ${path}: ${v.id} (${v.impact}) ${v.help}`);
        for (const n of v.nodes.slice(0, 3)) console.log(`    ${n.target.join(" ")}`);
      }
      if (path === `/b/${SAMPLE}` || path === topicPage) {
        // every mark is there, in words as well as by its look, and nothing found word for word is marked as no source
        const marked = await page.evaluate(() => {
          const texts = (sel) => [...document.querySelectorAll(sel)].map((e) => e.textContent);
          const strip = document.querySelector("#strip .wts-check");
          return {
            nosource: texts("#briefing .wts-nosource"),
            dotted: [...document.querySelectorAll("#briefing .wts-nosource")].every((e) => getComputedStyle(e).textDecorationStyle === "dotted"),
            tag: texts("#briefing .wts-nosource__tag"),
            checked: texts("#briefing .wts-quote--checked"),
            checkedInNoSource: document.querySelectorAll("#briefing .wts-nosource .wts-quote--checked").length,
            missing: texts("#briefing .wts-quote--missing"),
            loaded: texts("#briefing .wts-loaded"),
            chips: [...document.querySelectorAll("#briefing .wts-chip")].map((c) => c.textContent),
            strip: strip ? strip.textContent.replace(/\s+/g, " ") : "",
            details: document.getElementById("check-details")?.textContent || "",
            record: !!document.querySelector("#record-panel .wts-slip mark"),
          };
        });
        const missing = [
          !marked.nosource.some((t) => t.startsWith(UNSUPPORTED) && t.includes("(no source)")) && "the sentence with no source is not marked",
          !marked.nosource.some((t) => t.startsWith(INVALID) && t.includes("(its citation did not match the source and was removed)"))
            && "the sentence whose citation failed is not marked",
          !marked.dotted && "a passage with no source is not underlined with dots",
          marked.tag.length !== 1 && "the first passage with no source does not say “No source”",
          !marked.checked.some((t) => t.includes(CHECKED) && t.includes("found word for word in source 1")) && "the quotation found is not marked",
          !marked.checked.some((t) => t.includes(BESIDE)) && "the quotation beside its citation is not shown as its source’s",
          marked.checkedInNoSource && "a quotation found word for word is marked as having no source",
          !marked.missing.some((t) => t.includes(MISQUOTE) && t.includes("not found word for word")) && "the quotation not found is not marked",
          !marked.loaded.some((t) => t.includes(LOADED) && t.includes("judgemental word")) && "the judgemental word is not marked",
          !marked.chips.length && "there are no source chips",
          marked.chips.some((c) => c !== "Source 1 Kenya, Security Council, 12 March 2026. Show the passage") && "a chip does not name its source",
          !/Checked against the UN record/.test(marked.strip) && "there is no check strip",
          !/!\s*3\s*of 4\s*To check\s*citations matched to the record/.test(marked.strip) && `the strip's citations count reads "${marked.strip}"`,
          !/!\s*2\s*of 3\s*To check\s*quotations found word for word/.test(marked.strip) && `the strip's quotations count reads "${marked.strip}"`,
          // as a topic's, the server shows it as it shows every saved briefing, judged again by today's checking
          // rules, which read the lead-in to Kenya's second quotation as a join: one passage with no source fewer
          !new RegExp(`!\\s*${path === topicPage ? 3 : 4}\\s*To check\\s*sentences without a source`).test(marked.strip)
            && `the strip's count with no source reads "${marked.strip}"`,
          !/did not match/.test(marked.details) && "the check details do not explain the citation that failed",
          width > 1000 && !marked.record && "the record is not beside the briefing",
        ].filter(Boolean);
        for (const m of missing) {
          failures++;
          console.log(`${scheme} ${width}px ${path}: ${m}`);
        }
        if (width < 1000) {
          // a chip opens the record in a sheet: focus moves in, Escape closes it, and focus goes back to the chip
          const chip = page.locator("#briefing .wts-chip").first();
          await chip.click();
          const open = await page.evaluate(() => ({
            dialog: !!document.querySelector('#sheet[role="dialog"][aria-modal="true"]'),
            focus: document.activeElement?.id,
            mark: !!document.querySelector("#sheet .wts-passage mark"),
          }));
          const opened = await page.evaluate(() => window.axe.run(document.getElementById("sheet"),
            { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } }));
          for (const v of opened.violations.filter((v) => v.impact === "serious" || v.impact === "critical")) {
            failures++;
            console.log(`${scheme} ${width}px ${path} (the sheet open): ${v.id} (${v.impact}) ${v.help}`);
          }
          await page.keyboard.press("Escape");
          const closed = await page.evaluate(() => ({ gone: !document.getElementById("sheet"),
            back: document.activeElement?.classList.contains("wts-chip") }));
          const sheet = [
            !open.dialog && "a chip does not open the sheet as a dialog",
            open.focus !== "sheet-head" && "focus does not move into the sheet",
            !open.mark && "the sheet does not highlight the quoted words",
            !closed.gone && "Escape does not close the sheet",
            !closed.back && "focus does not go back to the chip",
          ].filter(Boolean);
          for (const m of sheet) {
            failures++;
            console.log(`${scheme} ${width}px ${path}: ${m}`);
          }
        }
      }
      if (path.startsWith("/b/")) {
        // the same question on Where MPs Stand, after the briefing, named and with its spine: on a written briefing only
        const offer = await page.evaluate(() => ({
          shown: !document.getElementById("sisters").hidden,
          links: [...document.querySelectorAll("#sister-links a")].map((a) => ({
            href: a.getAttribute("href"), text: a.textContent.trim(), spine: !!a.querySelector("svg.wts-spine.wts-cloth--mps") })),
        }));
        const mps = offer.links.find((l) => l.href.startsWith("https://wherempsstand.com/"));
        const problems = path === `/b/${SAMPLE}` ? [
          !offer.shown && "the links to sister sites are hidden",
          !mps && "there is no link to Where MPs Stand",
          mps && mps.href !== MPS_LINK && `the link to Where MPs Stand is ${mps.href}, not ${MPS_LINK}`,
          mps && mps.text !== "Ask the same question on Where MPs Stand" && `the link to Where MPs Stand reads "${mps.text}"`,
          mps && !mps.spine && "the link to Where MPs Stand has no spine",
        ] : [(offer.shown || offer.links.length) && "a briefing that was not written offers the question to a sister site"];
        // the question is the page's one heading of the first rank, the display heading is not shown, and no heading
        // a reader can see or hear is empty (decision 54); "No records found" offers "Try another question"
        const heads = await page.evaluate(() => ({
          h1: [...document.querySelectorAll("h1")].filter((h) => h.checkVisibility()).map((h) => h.textContent),
          empty: [...document.querySelectorAll("h1, h2, h3, h4, h5, h6")].filter((h) => !h.closest("[hidden]")
            && getComputedStyle(h).display !== "none" && !h.textContent.trim()).length,
          another: [...document.querySelectorAll(".try-another button")].filter((b) => b.checkVisibility()).length,
        }));
        const question = saved[path.slice(3)]?.question;
        const want = path === `/b/${FAILED}` ? null : question;
        [
          want && JSON.stringify(heads.h1) !== JSON.stringify([want]) && `the page's h1 is ${JSON.stringify(heads.h1)}, not the question`,
          heads.h1.length !== 1 && `the page has ${heads.h1.length} headings of the first rank shown`,
          heads.empty && `${heads.empty} heading(s) shown are empty`,
          path === `/b/${NO_RECORDS}` && heads.another !== 1 && "“No records found” does not offer “Try another question”",
          path !== `/b/${NO_RECORDS}` && heads.another && "a written briefing offers “Try another question”",
        ].filter(Boolean).forEach((m) => problems.push(m));
        for (const m of problems.filter(Boolean)) {
          failures++;
          console.log(`${scheme} ${width}px ${path}: ${m}`);
        }
      }
      if (path === votePage || path === councilVote || path === councilDraft || path === explainedVote) {
        // the vote's page is written on the server: its table, its totals and the family's words for anyone named
        const vote = await page.evaluate(() => ({
          h1: document.querySelectorAll("h1").length,
          lists: document.querySelectorAll("ul.vote-list li").length,
          explanations: document.querySelectorAll("#explanations + p + ol li").length,
          totals: document.querySelectorAll("table.vote-totals tbody tr").length,
          named: !!document.querySelector('.vote-side a[href="/named"]')
            && document.querySelector('.vote-side a[href="/named"]').textContent === "If you’re named on this site",
          data: [...document.querySelectorAll('script[type="application/ld+json"]')].map((s) => JSON.parse(s.textContent))
            .map((d) => d["@type"] || (d["@graph"] ? "publisher" : null)),
        }));
        const problems = [
          vote.h1 !== 1 && "the vote's page does not have one heading of the first rank",
          !vote.lists && "the vote's page lists no countries",
          (path === votePage || path === explainedVote ? vote.totals !== 4 : !vote.totals) && "the vote's page has no table of totals",
          // the sample's two explanations of vote (decision 31), on the Assembly vote CI writes them for
          path === explainedVote && vote.explanations !== 2 && "the vote's page does not list its explanations of vote",
          !vote.named && "the vote's page does not link to If you're named on this site",
          vote.data.join() !== "publisher,BreadcrumbList" && "the vote's page carries structured data other than the kit's publisher block and its breadcrumbs",
        ].filter(Boolean);
        for (const m of problems) {
          failures++;
          console.log(`${scheme} ${width}px ${path}: ${m}`);
        }
      }
      if (path === countryPage) {
        const country = await page.evaluate(() => ({
          h1: document.querySelectorAll("h1").length,
          form: document.querySelector("form.country-ask")?.getAttribute("action"),
          question: document.querySelector("form.country-ask textarea[name=q]")?.value,
          // the home page's three choices, shown when the site writes briefings (the owner, 4 December 2026)
          kinds: [...document.querySelectorAll("form.country-ask input[name=kind]")].map((i) => i.value),
          legend: document.querySelector("form.country-ask fieldset legend")?.textContent,
          controls: [...document.querySelectorAll("form.country-ask label.wts-choice, form.country-ask button, form.country-ask textarea")]
            .map((c) => { const r = c.getBoundingClientRect(); return { l: r.left, r: r.right, w: r.width, h: r.height }; }),
          data: [...document.querySelectorAll('script[type="application/ld+json"]')].map((s) => JSON.parse(s.textContent))
            .map((d) => d["@type"] || (d["@graph"] ? "publisher" : null)),
        }));
        const problems = [
          country.h1 !== 1 && "the country's page does not have one heading of the first rank",
          country.form !== "/" && "the country's question is not a form to the home page",
          !(country.question || "").includes("Kenya") && "the country's question does not name it",
          country.kinds.length && (country.kinds.join() !== "summary,comprehensive,sources" || country.legend !== "What to show")
            && `the country's question offers "${country.kinds.join()}", not the home page's three choices`,
          country.controls.some((c) => c.w < 24 || c.h < 24) && "a control of the country's question is smaller than 24 by 24 pixels",
          country.controls.some((c) => c.l < 0 || c.r > width + 0.5) && "a control of the country's question runs off the side",
          country.data.join() !== "publisher,BreadcrumbList" && "the country's page carries structured data other than the kit's publisher block and its breadcrumbs",
        ].filter(Boolean);
        for (const m of problems) {
          failures++;
          console.log(`${scheme} ${width}px ${path}: ${m}`);
        }
      }
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      if (overflow > 1) {
        failures++;
        console.log(`${scheme} ${width}px ${path}: the page scrolls sideways by ${overflow}px`);
      }
    }
    // The home page's question box with briefings on (decision 33). The site under test has no model, so above it
    // showed no choices and "Find sources": here /api/meta is answered as the live site answers it, and /api/ask is
    // answered by this script, so the three choices are checked as they look and for what each one sends.
    await ctx.route("**/api/meta", async (route) => {
      const res = await route.fetch();
      await route.fulfill({ response: res, json: { ...(await res.json()), briefings: true } });
    });
    const sent = [];
    await ctx.route("**/api/ask", (route) => {
      sent.push(route.request().postDataJSON());
      return route.fulfill({ status: 200, contentType: "text/event-stream",
        body: 'event: final\ndata: {"type":"final","answer":null,"usage":null,"note":""}\n\n' });
    });
    for (const w of width < 1000 ? [width, 360] : [width]) {
      const at = `${scheme} ${w}px the question box`;
      const fail = (m) => { failures++; console.log(`${at}: ${m}`); };
      const axeHome = async (when) => {
        await page.addScriptTag({ content: axe });
        const result = await page.evaluate(async () =>
          window.axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } }));
        for (const v of result.violations.filter((v) => v.impact === "serious" || v.impact === "critical")) {
          fail(`${when}: ${v.id} (${v.impact}) ${v.help}`);
          for (const n of v.nodes.slice(0, 3)) console.log(`    ${n.target.join(" ")}`);
        }
      };
      await page.setViewportSize({ width: w, height: 1000 });
      await page.goto(base + "/", { waitUntil: "networkidle" }).catch(() => {});
      sent.length = 0;
      await axeHome("with its choices");
      const box = await page.evaluate(() => {
        const rect = (e) => { const r = e.getBoundingClientRect(); return { l: r.left, t: r.top, r: r.right, b: r.bottom, w: r.width, h: r.height }; };
        const labels = [...document.querySelectorAll("#ask fieldset label")];
        return {
          legend: document.querySelector("#ask fieldset legend")?.textContent,
          choices: labels.map((l) => l.textContent.trim().replace(/\s+/g, " ")),
          shown: labels.every((l) => l.checkVisibility()),
          rects: [...labels, document.getElementById("go"), document.getElementById("q")].map(rect),
          name: document.querySelector('label[for="q"]')?.textContent.trim(),
          go: document.getElementById("go").textContent,
          sideways: document.documentElement.scrollWidth - window.innerWidth,
        };
      });
      const overlap = (a, b) => a.l < b.r - 0.5 && b.l < a.r - 0.5 && a.t < b.b - 0.5 && b.t < a.b - 0.5;
      [
        box.legend !== "What to show" && "the choices are not in a fieldset with its legend",
        box.choices.join(" | ") !== "Executive summary (AI) | Detailed briefing (AI, longer) | Sources only (no AI)"
          && `the choices read "${box.choices.join(" | ")}"`,
        !box.shown && "a choice is not shown",
        box.name !== "Your question" && "the box has no label",
        box.go !== "Ask" && `the button reads "${box.go}"`,
        box.rects.some((r) => r.w < 24 || r.h < 24) && "a control is smaller than 24 by 24 pixels",
        box.rects.some((r) => r.l < 0 || r.r > w + 0.5) && "a control runs off the side of the screen",
        box.rects.some((a, i) => box.rects.some((b, j) => i < j && overlap(a, b))) && "two controls overlap",
        box.sideways > 1 && `the page scrolls sideways by ${box.sideways}px`,
      ].filter(Boolean).forEach(fail);
      // the header's menu (decision 34): the five links, on one line at every width, none smaller than 24 by 24
      // pixels or off the side of the screen (Votes was added on condition that it fits at 360px)
      const menu = await page.evaluate(() => [...document.querySelectorAll("header nav.wts-nav a")].map((a) => {
        const r = a.getBoundingClientRect();
        return { text: a.textContent.trim(), l: r.left, t: r.top, r: r.right, w: r.width, h: r.height };
      }));
      [
        menu.map((m) => m.text).join(" | ") !== "Ask | Topics | Countries | Votes | About"
          && `the menu reads "${menu.map((m) => m.text).join(" | ")}"`,
        new Set(menu.map((m) => Math.round(m.t))).size !== 1 && "the menu is not on one line",
        menu.some((m) => m.w < 24 || m.h < 24) && "a link in the menu is smaller than 24 by 24 pixels",
        menu.some((m) => m.l < 0 || m.r > w + 0.5) && "the menu runs off the side of the screen",
      ].filter(Boolean).forEach(fail);
      // asked with nothing typed: the box says so in its status line, and focus goes to the box
      await page.locator("#go").click();
      const empty = await page.evaluate(() => ({
        hint: document.getElementById("q-hint").textContent, role: document.getElementById("q-hint").getAttribute("role"),
        described: document.getElementById("q").getAttribute("aria-describedby"), focus: document.activeElement?.id }));
      [
        empty.hint !== "Type a question first." && `asked with nothing typed, the box says "${empty.hint}"`,
        (empty.role !== "status" || empty.described !== "q-hint") && "the hint is not a status the box is described by",
        empty.focus !== "q" && "asked with nothing typed, focus does not go to the box",
        sent.length && "a question was sent with nothing typed",
      ].filter(Boolean).forEach(fail);
      await axeHome("with its hint");
      // "Clear" (decision 54): not there with the box empty; once something is typed, beside Ask on the same line,
      // at least 24 by 24 pixels, overlapping nothing; it empties the box and puts the cursor back in it
      const hiddenFirst = await page.locator("#clear").isHidden();
      await page.locator("#q").fill(sample.question);
      const typed = await page.evaluate(() => {
        const rect = (e) => { const r = e.getBoundingClientRect(); return { l: r.left, t: r.top, r: r.right, b: r.bottom, w: r.width, h: r.height }; };
        return { q: rect(document.getElementById("q")), go: rect(document.getElementById("go")),
          clear: rect(document.getElementById("clear")), name: document.getElementById("clear").textContent };
      });
      await page.locator("#clear").click();
      const cleared = await page.evaluate(() => ({ value: document.getElementById("q").value,
        focus: document.activeElement?.id, hidden: document.getElementById("clear").hidden }));
      [
        !hiddenFirst && "Clear is shown with nothing typed",
        typed.name !== "Clear" && `Clear reads "${typed.name}"`,
        (Math.abs(typed.go.t - typed.q.t) > 1 || Math.abs(typed.clear.t - typed.go.t) > 1) && "Ask or Clear drops to a line of its own",
        (typed.clear.w < 24 || typed.clear.h < 24) && "Clear is smaller than 24 by 24 pixels",
        typed.clear.r > w + 0.5 && "Clear runs off the side of the screen",
        [typed.q, typed.go].some((r) => overlap(r, typed.clear)) && "Clear overlaps the box or Ask",
        cleared.value !== "" && "Clear does not empty the box",
        cleared.focus !== "q" && "Clear does not put the cursor back in the box",
        !cleared.hidden && "Clear is still shown after the box is emptied",
      ].filter(Boolean).forEach(fail);
      // each choice sends what it says, and the button says what it will do
      for (const [choice, button, mode, sourcesOnly] of [["summary", "Ask", "summary", false],
        ["comprehensive", "Ask", "comprehensive", false], ["sources", "Find", "summary", true]]) {
        sent.length = 0;
        await page.goto(base + "/", { waitUntil: "networkidle" }).catch(() => {});
        await page.locator("#q").fill(sample.question);
        await page.locator(`#ask input[name=kind][value=${choice}]`).check();
        const reads = await page.locator("#go").textContent();
        await page.locator("#q").press("Enter");
        await page.waitForFunction(() => !document.getElementById("result").hidden, null, { timeout: 5000 }).catch(() => {});
        const want = JSON.stringify([{ question: sample.question, mode, sources_only: sourcesOnly }]);
        if (reads !== button) fail(`with "${choice}" chosen the button reads "${reads}"`);
        if (JSON.stringify(sent) !== want) fail(`"${choice}" sent ${JSON.stringify(sent)}, not ${want}`);
      }
    }
    await ctx.close();
  }
}
{
  // 320 pixels wide, which is 400% zoom on a 1280-pixel screen: no page scrolls sideways (WCAG 1.4.10, and the
  // accessibility statement's claim)
  const ctx = await browser.newContext({ viewport: { width: 320, height: 800 } });
  for (const [id, body] of Object.entries(saved)) {
    await ctx.route(`**/api/briefings/${id}`, (route) =>
      route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) }));
  }
  const page = await ctx.newPage();
  for (const path of pages) {
    await page.goto(base + path, { waitUntil: "networkidle" }).catch(() => {});
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    if (overflow > 1) {
      failures++;
      console.log(`320px ${path}: the page scrolls sideways by ${overflow}px`);
    }
  }
  await ctx.close();
}
await browser.close();
console.log(failures ? `${failures} accessibility problem(s) found`
  : `No serious accessibility problems on ${pages.length} pages, the sample briefing's marks are all there in words ` +
    "(on its saved page and as a topic's, in the server's HTML too), only a written briefing offers the same " +
    "question on Where MPs Stand, the vote pages carry their table, the country pages their form, the header's " +
    "menu is five links on one line, the question box's three choices each send what they say, and no page " +
    "scrolls sideways at 320 pixels; a briefing's question is its page's one heading, and Clear works beside Ask");
process.exit(failures ? 1 : 0);

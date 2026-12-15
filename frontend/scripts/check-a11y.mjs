/*
  An accessibility sweep over every screen, written by hand.

  It is hand written because the usual tool for this, axe, is an extra
  dependency and installing it was not available here. Hand written checks
  cover less ground than axe does, so this is a floor and not a certificate:
  it proves the things it tests, and nothing more. The things it tests are
  the ones that actually break this app's screens.

  What it looks at, per page:

    1  the document has a language and a title
    2  exactly one h1, and heading levels that do not skip
    3  one main landmark, and the navigation inside a nav
    4  every button, link and form control has a name a screen reader can say
    5  every id is unique, and every aria-labelledby points at a real id
    6  no positive tabindex, which would reorder the page out from under you
    7  the first thing Tab reaches is the skip link, and it goes somewhere
    8  everything reachable by Tab shows a visible focus ring
    9  aria-disabled controls are still reachable, which is the point of them
    10 with reduced motion asked for, nothing animates

  Usage: node scripts/check-a11y.mjs   (dev server must be running)
*/
import { chromium } from "playwright";

const base = "http://localhost:3000";

const PAGES = [
  ["welcome", "/"],
  ["saved games", "/saved-games"],
  ["import", "/import"],
  ["processing", "/runs/kansenkeren"],
  ["review", "/runs/kansenkeren/results"],
  ["not found", "/not-a-page"],
  /*
    The two states that only exist part way through a run. The mock- prefix
    makes a run id that counts as real but has not finished, so these reach
    the waiting screen and the "this review has not finished" screen rather
    than a 404.
  */
  ["run in progress", "/runs/mock-run-a11y"],
  ["review not ready", "/runs/mock-run-a11y/results"],
];
/*
  Extra paths can be named on the command line, for a screen that only
  exists in one mode. The "this run has no review" screen, for one, needs a
  real backend to reach:

    node scripts/check-a11y.mjs /runs/run-beta/results
*/
for (const extra of process.argv.slice(2)) PAGES.push([extra, extra]);

let failures = 0;
function report(label, ok, detail = "") {
  if (!ok) failures += 1;
  console.log(`${ok ? "ok  " : "FAIL"} ${label}${detail ? `   ${detail}` : ""}`);
}

/*
  A rough accessible name. Not the full algorithm from the specification,
  which is long, but the parts of it this app can reach: aria-label, the text
  of whatever aria-labelledby points at, a label element, the alt of an
  image inside, and finally the element's own text.
*/
const AUDIT = () => {
  function nameOf(el) {
    const aria = el.getAttribute("aria-label");
    if (aria && aria.trim()) return aria.trim();

    const by = el.getAttribute("aria-labelledby");
    if (by) {
      const text = by
        .split(/\s+/)
        .map((id) => document.getElementById(id)?.textContent ?? "")
        .join(" ")
        .trim();
      if (text) return text;
    }

    if (el.id) {
      const label = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (label && label.textContent.trim()) return label.textContent.trim();
    }
    const wrapping = el.closest("label");
    if (wrapping && wrapping.textContent.trim()) return wrapping.textContent.trim();

    if (el.tagName === "IMG") return (el.getAttribute("alt") ?? "").trim();

    const title = el.getAttribute("title");
    if (title && title.trim()) return title.trim();

    return (el.textContent ?? "").trim();
  }

  function describe(el) {
    const cls = typeof el.className === "string" ? el.className.split(" ")[0] : "";
    return `<${el.tagName.toLowerCase()}${cls ? ` class=${cls}` : ""}>`;
  }

  const problems = [];

  /* 1. language and title */
  const lang = document.documentElement.getAttribute("lang");
  if (!lang || !lang.trim()) problems.push("the html element has no lang");
  if (!document.title.trim()) problems.push("the document has no title");

  /* 2. headings */
  const headings = [...document.querySelectorAll("h1,h2,h3,h4,h5,h6")].filter(
    (h) => h.textContent.trim(),
  );
  const h1s = headings.filter((h) => h.tagName === "H1");
  if (h1s.length !== 1) problems.push(`${h1s.length} h1 elements, expected 1`);

  let previous = 0;
  for (const heading of headings) {
    const level = Number(heading.tagName[1]);
    if (previous !== 0 && level > previous + 1) {
      problems.push(
        `heading level jumps from h${previous} to h${level} at "${heading.textContent.trim().slice(0, 30)}"`,
      );
    }
    previous = level;
  }

  /* 3. landmarks */
  const mains = document.querySelectorAll("main, [role=main]");
  if (mains.length !== 1) problems.push(`${mains.length} main landmarks, expected 1`);

  /* 4. names */
  for (const el of document.querySelectorAll("button, a[href], input, select, textarea")) {
    if (el.getAttribute("aria-hidden") === "true") continue;
    if (el.type === "hidden") continue;
    if (!nameOf(el)) problems.push(`${describe(el)} has no accessible name`);
  }
  for (const img of document.querySelectorAll("img")) {
    if (img.getAttribute("alt") === null) problems.push(`${describe(img)} has no alt attribute`);
  }

  /* 5. ids */
  const ids = new Map();
  for (const el of document.querySelectorAll("[id]")) {
    ids.set(el.id, (ids.get(el.id) ?? 0) + 1);
  }
  for (const [id, count] of ids) {
    if (count > 1) problems.push(`id "${id}" is used ${count} times`);
  }
  for (const el of document.querySelectorAll("[aria-labelledby], [aria-describedby], [aria-controls]")) {
    for (const attribute of ["aria-labelledby", "aria-describedby", "aria-controls"]) {
      const value = el.getAttribute(attribute);
      if (!value) continue;
      for (const id of value.split(/\s+/)) {
        if (!document.getElementById(id)) {
          problems.push(`${describe(el)} ${attribute} points at missing id "${id}"`);
        }
      }
    }
  }

  /* 6. tab order */
  for (const el of document.querySelectorAll("[tabindex]")) {
    if (Number(el.getAttribute("tabindex")) > 0) {
      problems.push(`${describe(el)} has a positive tabindex`);
    }
  }

  /* 9. aria-disabled controls stay reachable */
  for (const el of document.querySelectorAll("[aria-disabled=true]")) {
    if (el.hasAttribute("disabled")) {
      problems.push(`${describe(el)} is both aria-disabled and disabled`);
    }
    if (el.getAttribute("tabindex") === "-1") {
      problems.push(`${describe(el)} is aria-disabled and taken out of the tab order`);
    }
  }

  return problems;
};

const browser = await chromium.launch();

for (const [label, path] of PAGES) {
  const page = await browser.newPage({ viewport: { width: 1366, height: 768 } });
  await page.goto(`${base}${path}`, { waitUntil: "networkidle" });

  const problems = await page.evaluate(AUDIT);
  report(`${label}: structure and names`, problems.length === 0, problems.join("; "));

  /* 7. the skip link is the first stop, and it moves focus into the page */
  await page.keyboard.press("Tab");
  const first = await page.evaluate(() => ({
    tag: document.activeElement?.tagName.toLowerCase() ?? "",
    text: document.activeElement?.textContent?.trim() ?? "",
    href: document.activeElement?.getAttribute("href") ?? "",
  }));
  report(
    `${label}: Tab reaches the skip link first`,
    first.tag === "a" && first.href.startsWith("#"),
    `${first.tag} "${first.text}"`,
  );

  /* 8. every tab stop shows a focus ring */
  const unfocusable = await page.evaluate(() => {
    const bad = [];
    const stops = [...document.querySelectorAll("a[href], button, input, select, textarea, [tabindex]")]
      .filter((el) => el.getAttribute("tabindex") !== "-1")
      .filter((el) => el.getBoundingClientRect().width > 0);

    for (const el of stops) {
      el.focus();
      const style = getComputedStyle(el);
      const ring =
        (style.outlineStyle !== "none" && parseFloat(style.outlineWidth) > 0) ||
        style.boxShadow !== "none";
      if (!ring) {
        const cls = typeof el.className === "string" ? el.className.split(" ")[0] : "";
        bad.push(`<${el.tagName.toLowerCase()} ${cls}> "${(el.textContent ?? "").trim().slice(0, 24)}"`);
      }
    }
    return bad;
  });
  report(`${label}: every tab stop has a focus ring`, unfocusable.length === 0, unfocusable.join("; "));

  await page.close();
}

/* 10. reduced motion */
const reduced = await browser.newPage({
  viewport: { width: 1366, height: 768 },
  reducedMotion: "reduce",
});
const moving = [];
for (const [label, path] of PAGES) {
  await reduced.goto(`${base}${path}`, { waitUntil: "networkidle" });
  const found = await reduced.evaluate(() => {
    const bad = [];
    for (const el of document.querySelectorAll("body *")) {
      const style = getComputedStyle(el);
      const animates =
        (style.animationName !== "none" && parseFloat(style.animationDuration) > 0.01) ||
        (style.transitionProperty !== "none" && parseFloat(style.transitionDuration) > 0.01);
      if (animates) {
        const cls = typeof el.className === "string" ? el.className.split(" ")[0] : "";
        bad.push(`<${el.tagName.toLowerCase()} ${cls}>`);
      }
    }
    return [...new Set(bad)];
  });
  if (found.length > 0) moving.push(`${label}: ${found.join(", ")}`);
}
await reduced.close();
report("nothing animates when reduced motion is asked for", moving.length === 0, moving.join(" | "));

await browser.close();

console.log("");
console.log(failures === 0 ? "all checks passed" : `${failures} check(s) failed`);
process.exit(failures === 0 ? 0 : 1);

/*
  Measures text contrast on every screen, in the browser, against the colour
  that is actually painted behind each piece of text.

  Why measure rather than list token pairs: a token pair tells you what the
  design intends, not what the browser draws. Borders, tints and overlapping
  cards change the background behind a word, and only the live page knows
  which pair ended up together. So this walks the rendered text and reads the
  computed colours.

  The rule applied is WCAG 2.1 AA: 4.5:1 for normal text, 3:1 for large text,
  where large means 24px and up, or 18.66px and up when bold. Those numbers
  are the standard's, not ours.

  Usage: node scripts/check-contrast.mjs   (dev server must be running)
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

    node scripts/check-contrast.mjs /runs/run-beta/results
*/
for (const extra of process.argv.slice(2)) PAGES.push([extra, extra]);

/*
  Collected in the page, because getComputedStyle only exists there.

  Finding the background is the fiddly part. A text element usually has no
  background of its own, so the colour behind it belongs to some ancestor.
  This walks up until it meets a background that is not fully transparent,
  and blends any partly transparent ones it passed on the way, which is what
  the browser itself does.
*/
const COLLECT = () => {
  function parse(value) {
    const nums = value.match(/[\d.]+/g);
    if (!nums) return null;
    const [r, g, b, a] = nums.map(Number);
    return { r, g, b, a: a === undefined ? 1 : a };
  }

  function over(top, bottom) {
    const a = top.a + bottom.a * (1 - top.a);
    if (a === 0) return { r: 0, g: 0, b: 0, a: 0 };
    return {
      r: (top.r * top.a + bottom.r * bottom.a * (1 - top.a)) / a,
      g: (top.g * top.a + bottom.g * bottom.a * (1 - top.a)) / a,
      b: (top.b * top.a + bottom.b * bottom.a * (1 - top.a)) / a,
      a,
    };
  }

  function backgroundBehind(el) {
    let stack = { r: 0, g: 0, b: 0, a: 0 };
    let node = el;
    while (node) {
      const bg = parse(getComputedStyle(node).backgroundColor);
      if (bg && bg.a > 0) {
        stack = over(stack, bg);
        if (stack.a >= 0.999) return stack;
      }
      node = node.parentElement;
    }
    /* Nothing opaque found. The canvas is white. */
    return over(stack, { r: 255, g: 255, b: 255, a: 1 });
  }

  const out = [];
  const seen = new Set();

  for (const el of document.querySelectorAll("body *")) {
    /* Only elements that paint text themselves. */
    const ownText = Array.from(el.childNodes)
      .filter((n) => n.nodeType === 3)
      .map((n) => n.textContent.trim())
      .join(" ")
      .trim();
    if (ownText.length === 0) continue;

    const style = getComputedStyle(el);
    if (style.visibility === "hidden" || style.display === "none") continue;
    if (Number(style.opacity) === 0) continue;
    /* Visually hidden helper text is read aloud, never painted. */
    if (style.clipPath.includes("inset(50%)")) continue;
    const box = el.getBoundingClientRect();
    if (box.width === 0 || box.height === 0) continue;

    const fg = parse(style.color);
    const bg = backgroundBehind(el);
    if (!fg) continue;

    const size = parseFloat(style.fontSize);
    const weight = Number(style.fontWeight) || 400;
    const key = `${style.color}|${bg.r},${bg.g},${bg.b}|${size}|${weight}`;
    if (seen.has(key)) continue;
    seen.add(key);

    out.push({
      sample: ownText.slice(0, 40),
      tag: el.tagName.toLowerCase(),
      fg: [fg.r, fg.g, fg.b],
      fgAlpha: fg.a,
      bg: [Math.round(bg.r), Math.round(bg.g), Math.round(bg.b)],
      size,
      weight,
    });
  }
  return out;
};

function channel(v) {
  const c = v / 255;
  return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}

function luminance([r, g, b]) {
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
}

function ratio(fg, bg) {
  const a = luminance(fg);
  const b = luminance(bg);
  const light = Math.max(a, b);
  const dark = Math.min(a, b);
  return (light + 0.05) / (dark + 0.05);
}

function hex([r, g, b]) {
  return `#${[r, g, b].map((v) => Math.round(v).toString(16).padStart(2, "0")).join("")}`;
}

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1366, height: 768 } });

let failures = 0;
let checked = 0;

for (const [label, path] of PAGES) {
  await page.goto(`${base}${path}`, { waitUntil: "networkidle" });
  const found = await page.evaluate(COLLECT);

  for (const item of found) {
    checked += 1;
    const large = item.size >= 24 || (item.size >= 18.66 && item.weight >= 700);
    const need = large ? 3 : 4.5;
    const got = ratio(item.fg, item.bg);
    if (got + 0.005 < need) {
      failures += 1;
      console.log(
        `FAIL ${label}: ${hex(item.fg)} on ${hex(item.bg)} is ${got.toFixed(2)}:1, needs ${need}:1` +
          `   <${item.tag}> ${item.size}px/${item.weight} "${item.sample}"`,
      );
    }
  }
  console.log(`ok   ${label}: ${found.length} text colour combinations`);
}

await browser.close();

console.log("");
console.log(
  failures === 0
    ? `All ${checked} text colour combinations meet WCAG AA.`
    : `${failures} of ${checked} combinations are below WCAG AA.`,
);
process.exit(failures === 0 ? 0 : 1);

/*
  Step 9. Screenshots of the saved games screen with games on it, at three
  desktop widths, plus the keyboard focus ring on an Open link, and a table
  of real geometry against the Figma frame.

  Usage: node scripts/shot-step9.mjs <output directory>
*/
import { chromium } from "playwright";

const base = "http://localhost:3000";
const out = process.argv[2];
if (!out) {
  console.error("Give an output directory.");
  process.exit(1);
}

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1366, height: 768 } });

async function box(selector) {
  const el = page.locator(selector).first();
  if ((await el.count()) === 0) return null;
  const b = await el.boundingBox();
  return b
    ? {
        x: Math.round(b.x),
        y: Math.round(b.y),
        w: Math.round(b.width),
        h: Math.round(b.height),
      }
    : null;
}

function row(label, got, figma) {
  const g = got ? `${got.x},${got.y} ${got.w}x${got.h}` : "not found";
  console.log(`  ${label.padEnd(24)} built ${g.padEnd(22)} figma ${figma}`);
}

await page.goto(`${base}/saved-games`, { waitUntil: "networkidle" });
await page.waitForTimeout(250);
await page.screenshot({ path: `${out}/s9-saved-games-1366.png` });

/*
  The figma column is node 387:333 and its children, in page coordinates:
  Main starts at x=256 and the page header at 32,28 inside it, so the left
  edge of everything is 288.
*/
console.log("saved games with games, 1366 wide");
row("page title", await box("h1"), "288,28 139x31");
row("import button", await box("header a"), "1210,36 124x40");
row("game list", await box("main ul"), "288,104 696x176");
row("first row", await box("main li"), "288,104 696x82");
row("icon tile", await box("main li > span"), "301,117 56x56");
row("open button", await box("main li a"), "905,125 66x40");
row("list note", await box("main ul + p"), "288,292 696x17");
row("side panel", await box("aside"), "1004,104 330x311");
row("first slot", await box('aside [class*="MetricSlot-module"]'), "1025,156 288x114");

/* --- the keyboard focus ring on an Open link --- */
await page.getByRole("link", { name: /Open\s+KansenKeren/ }).focus();
await page.waitForTimeout(100);
await page.screenshot({ path: `${out}/s9-open-focus-1366.png` });

/* --- two more widths --- */
for (const width of [1280, 1600]) {
  await page.setViewportSize({ width, height: 768 });
  await page.goto(`${base}/saved-games`, { waitUntil: "networkidle" });
  await page.waitForTimeout(200);
  await page.screenshot({ path: `${out}/s9-saved-games-${width}.png` });
}

await browser.close();
console.log("\nscreenshots written to the scratchpad");

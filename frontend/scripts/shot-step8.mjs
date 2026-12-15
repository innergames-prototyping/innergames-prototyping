/*
  Step 8. Screenshots of the results screen at three desktop widths, one per
  view, plus the chart tooltip and the keyboard focus ring on the tabs, and a
  table of real geometry against the Figma frames.

  Usage: node scripts/shot-step8.mjs <output directory>
*/
import { chromium } from "playwright";

const base = "http://localhost:3000";
const resultsPath = "/runs/kansenkeren/results";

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
  console.log(`  ${label.padEnd(28)} built ${g.padEnd(22)} figma ${figma}`);
}

await page.goto(`${base}${resultsPath}`, { waitUntil: "networkidle" });
await page.getByRole("tab", { name: "Overview" }).waitFor();
await page.waitForTimeout(200);
await page.screenshot({ path: `${out}/s8-results-overview-1366.png` });

/*
  The figma column is read off node 387:288 and its children, converted to
  page coordinates: Main starts at x=256 and the page header at 32,24 inside
  it, so the left edge of everything is 288.
*/
console.log("results screen, 1366 wide");
row("page title", await box("h1"), "288,24 127x28");
row("players filter", await box('[role="group"][aria-label="Player count"]'), "1176,36 158x27");
row("result summary", await box('[class*="ResultsView-module"][class*="summary"]'), "288,90 706x155");
row("first metric slot", await box('[class*="MetricSlot-module"]'), "288,135 227 wide");
row("result views", await box('[class*="ResultsView-module"][class*="views"]'), "288,261 706x394");
row("tab row", await box('[role="tablist"]'), "288,261 706x36");
row("panel", await box('[role="tabpanel"]'), "288,313 706 wide");
row("actions, back button", await box("main a[href='/saved-games']"), "288,704 167x40");
row("chart plot area", await box('[class*="SessionChart-module"] [class*="area"]'), "600x169, inside a 600x252 plot");

/* --- the chart tooltip, Figma node 515:341 --- */
await page.getByRole("button", { name: /typical session/ }).first().hover();
await page.waitForTimeout(150);
await page.screenshot({ path: `${out}/s8-chart-tooltip-1366.png` });
await page.mouse.move(0, 0);

/* --- the keyboard focus ring on the tabs --- */
await page.getByRole("tab", { name: "Overview" }).focus();
await page.waitForTimeout(100);
await page.screenshot({ path: `${out}/s8-tabs-focus-1366.png` });

/* --- one shot per view --- */
for (const view of ["Playtime", "Assumptions", "Details", "Outcome"]) {
  await page.getByRole("tab", { name: view }).click();
  await page.waitForTimeout(200);
  await page.screenshot({ path: `${out}/s8-results-${view.toLowerCase()}-1366.png` });
}

/* --- the other player counts, which the frame also has --- */
await page.getByRole("tab", { name: "Overview" }).click();
for (const count of ["2", "3"]) {
  await page
    .getByRole("group", { name: "Player count" })
    .getByRole("button", { name: count, exact: true })
    .click();
  await page.waitForTimeout(150);
  await page.screenshot({ path: `${out}/s8-results-players-${count}-1366.png` });
}

/* --- two more widths --- */
for (const width of [1280, 1600]) {
  await page.setViewportSize({ width, height: 768 });
  await page.goto(`${base}${resultsPath}`, { waitUntil: "networkidle" });
  await page.getByRole("tab", { name: "Overview" }).waitFor();
  await page.waitForTimeout(200);
  await page.screenshot({ path: `${out}/s8-results-${width}.png` });
}

/* --- the component sheet, which now carries the result components --- */
await page.setViewportSize({ width: 1366, height: 768 });
await page.goto(`${base}/components`, { waitUntil: "networkidle" });
await page.waitForTimeout(300);
await page.screenshot({ path: `${out}/s8-sheet-full.png`, fullPage: true });

await browser.close();
console.log("\nscreenshots written to the scratchpad");

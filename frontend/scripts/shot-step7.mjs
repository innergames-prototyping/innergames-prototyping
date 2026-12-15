/*
  Step 7. Screenshots of the import and processing screens at three desktop
  widths, plus the drag over state and the keyboard focus ring, and a table
  of real geometry against the Figma frames.
*/
import { chromium } from "playwright";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const base = "http://localhost:3000";
/*
  Where to put the images. Passed in rather than fixed, so nothing is written
  into the repository by accident.

  Usage: node scripts/shot-step7.mjs <output directory>
*/
const out = process.argv[2];
if (!out) {
  console.error("Give an output directory.");
  process.exit(1);
}

const dir = fs.mkdtempSync(path.join(os.tmpdir(), "shot7-"));
const files = [
  ["rulebook.pdf", 3200],
  ["board-image.png", 1600],
  ["card-sheet.pdf", 900],
].map(([name, bytes]) => {
  const full = path.join(dir, name);
  fs.writeFileSync(full, Buffer.alloc(bytes, 1));
  return full;
});

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1366, height: 768 } });

async function box(selector) {
  const el = page.locator(selector).first();
  if ((await el.count()) === 0) return null;
  const b = await el.boundingBox();
  return b ? { x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height) } : null;
}

function row(label, got, figma) {
  const g = got ? `${got.x},${got.y} ${got.w}x${got.h}` : "not found";
  console.log(`  ${label.padEnd(28)} built ${g.padEnd(22)} figma ${figma}`);
}

/* --- import, empty --- */
await page.goto(`${base}/import`, { waitUntil: "networkidle" });
await page.screenshot({ path: `${out}/s7-import-empty-1366.png` });

/* --- import, with files --- */
await page.locator("#import-files").setInputFiles(files);
await page.getByRole("heading", { name: "Files added" }).waitFor();
await page.waitForTimeout(200);
await page.screenshot({ path: `${out}/s7-import-files-1366.png` });

console.log("import screen, 1366 wide");
row("page title", await box("h1"), "288,26");
row("dropzone", await box('label[for="import-files"]'), "288,94 706x260");
row("files added card", await box("section:has(h2)"), "288,368 706x230");
row("first file row", await box("section:has(h2) li"), "305,411 672x52");
row("type tile", await box("section:has(h2) li > span"), "305,421 32x32");
row("right column", await box("aside"), "1014,94 320 wide");

/* --- drag over --- */
const zone = page.locator('label[for="import-files"]').first();
const transfer = await page.evaluateHandle(() => {
  const dt = new DataTransfer();
  dt.items.add(new File([new Uint8Array(1024)], "dragged.pdf", { type: "application/pdf" }));
  return dt;
});
await zone.dispatchEvent("dragenter", { dataTransfer: transfer });
await zone.dispatchEvent("dragover", { dataTransfer: transfer });
await page.waitForTimeout(150);
await page.screenshot({ path: `${out}/s7-import-dragover-1366.png` });
await zone.dispatchEvent("dragleave", { dataTransfer: transfer });

/* --- keyboard focus on the dropzone --- */
await page.goto(`${base}/import`, { waitUntil: "networkidle" });
await page.locator("#import-files").focus();
await page.keyboard.press("Shift+Tab");
await page.keyboard.press("Tab");
await page.waitForTimeout(100);
await page.screenshot({ path: `${out}/s7-import-focus-1366.png` });

/* --- processing, mid run --- */
await page.goto(`${base}/import`, { waitUntil: "networkidle" });
await page.locator("#import-files").setInputFiles(files);
await page.getByRole("heading", { name: "Files added" }).waitFor();
await page.getByRole("button", { name: "Start the review" }).click();
await page.waitForURL(/\/runs\/[^/]+$/);
const runPath = new URL(page.url()).pathname;
await page.getByText(/^Step \d of 3,/).waitFor();
await page.waitForTimeout(300);
await page.screenshot({ path: `${out}/s7-processing-1366.png` });

console.log("\nprocessing screen, 1366 wide");
row("page title", await box("h1"), "288,26");
row("processing card", await box("main div:has(> h2 + p + div)"), "288,94 706x219");
row("progress track", await box('[role="progressbar"]'), "313,192 656x10");
row("right column", await box("aside"), "1014,94 320 wide");

/* --- processing, finished --- */
await page.getByRole("link", { name: "View results" }).waitFor({ timeout: 20000 });
await page.waitForTimeout(400);
await page.screenshot({ path: `${out}/s7-processing-done-1366.png` });

/* --- two more widths --- */
for (const width of [1280, 1600]) {
  await page.setViewportSize({ width, height: 768 });
  await page.goto(`${base}/import`, { waitUntil: "networkidle" });
  await page.locator("#import-files").setInputFiles(files);
  await page.getByRole("heading", { name: "Files added" }).waitFor();
  await page.waitForTimeout(200);
  await page.screenshot({ path: `${out}/s7-import-${width}.png` });

  await page.goto(`${base}${runPath}`, { waitUntil: "networkidle" });
  await page.getByText(/^Step \d of 3,/).waitFor();
  await page.waitForTimeout(200);
  await page.screenshot({ path: `${out}/s7-processing-${width}.png` });
}

/* --- the component sheet --- */
await page.setViewportSize({ width: 1366, height: 768 });
await page.goto(`${base}/components`, { waitUntil: "networkidle" });
await page.waitForTimeout(300);
await page.screenshot({ path: `${out}/s7-sheet-full.png`, fullPage: true });

await browser.close();
fs.rmSync(dir, { recursive: true, force: true });
console.log("\nscreenshots written to the scratchpad");

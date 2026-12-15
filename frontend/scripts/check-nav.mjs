/*
  Clicks the controls that change the page and reports where each one lands,
  so navigation is checked by doing it rather than by reading the code.

  Usage: node scripts/check-nav.mjs
*/
import { chromium } from "playwright";

const base = "http://localhost:3000";

const checks = [
  { from: "/", label: "Get started" },
  { from: "/", label: "Import a game" },
  { from: "/", label: "Skip" },
  { from: "/saved-games", label: "Onboarding" },
  { from: "/import", label: "Saved games" },
];

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1366, height: 768 } });

for (const check of checks) {
  await page.goto(`${base}${check.from}`, { waitUntil: "networkidle" });
  const before = new URL(page.url()).pathname;
  await page.getByRole("link", { name: check.label, exact: true }).first().click();
  try {
    await page.waitForURL((url) => new URL(url).pathname !== before, { timeout: 5000 });
  } catch {
    /* stayed put; reported below as the same path */
  }
  await page.waitForLoadState("networkidle");
  const landed = new URL(page.url()).pathname;
  const active = await page.evaluate(
    () => document.querySelector('[aria-current="page"]')?.textContent?.trim() ?? "none",
  );
  console.log(
    `${check.from.padEnd(13)} "${check.label}"`.padEnd(32) +
      ` -> ${landed.padEnd(13)} active nav: ${active}`,
  );
}

await browser.close();

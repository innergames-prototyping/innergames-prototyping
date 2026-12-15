/*
  Screenshots a page with the first keyboard stop focused, so the focus ring
  and the skip link can be checked.

  Usage: node scripts/shot-focus.mjs <url> <out.png> [tabCount]
*/
import { chromium } from "playwright";

const [, , url, out, tabsArg] = process.argv;
const tabs = Number(tabsArg ?? 1);

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1366, height: 768 } });
await page.goto(url, { waitUntil: "networkidle" });
for (let i = 0; i < tabs; i += 1) {
  await page.keyboard.press("Tab");
}
await page.screenshot({ path: out });
await browser.close();
console.log(`saved: ${out} after ${tabs} tab press(es)`);

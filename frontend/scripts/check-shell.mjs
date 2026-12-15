/*
  Checks the things a screenshot cannot show: the keyboard tab order, whether
  the skip link really moves focus, and whether any page scrolls sideways at
  the desktop widths we care about.

  Usage: node scripts/check-shell.mjs
*/
import { chromium } from "playwright";

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1366, height: 768 } });

await page.goto("http://localhost:3000/saved-games", { waitUntil: "networkidle" });

const stops = [];
for (let i = 0; i < 7; i += 1) {
  await page.keyboard.press("Tab");
  stops.push(
    await page.evaluate(() => {
      const el = document.activeElement;
      if (!el) return "nothing";
      return `${el.tagName.toLowerCase()}  ${(el.textContent ?? "").trim().slice(0, 32)}`;
    }),
  );
}
console.log("tab order on /saved-games:");
stops.forEach((stop, i) => console.log(`  ${i + 1}. ${stop}`));

await page.goto("http://localhost:3000/saved-games", { waitUntil: "networkidle" });
await page.keyboard.press("Tab");
await page.keyboard.press("Enter");
const landed = await page.evaluate(
  () => document.activeElement?.id || document.activeElement?.tagName || "nothing",
);
console.log(`\nskip link moves focus to: ${landed}`);

console.log("\nhorizontal overflow:");
for (const width of [1280, 1366, 1600]) {
  await page.setViewportSize({ width, height: 768 });
  for (const path of ["/", "/saved-games", "/import"]) {
    await page.goto(`http://localhost:3000${path}`, { waitUntil: "networkidle" });
    const overflows = await page.evaluate(
      () =>
        document.documentElement.scrollWidth >
        document.documentElement.clientWidth,
    );
    console.log(`  ${width}px  ${path.padEnd(13)} ${overflows ? "YES" : "no"}`);
  }
}

await browser.close();

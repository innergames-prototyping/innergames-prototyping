/*
  Takes a screenshot of a page so it can be compared with its Figma frame.
  The default size is the Version 5 frame size, 1366 by 768.

  Usage:
    node scripts/screenshot.mjs <url> <out.png> [--full] [--width=1366] [--height=768]
*/
import { chromium } from "playwright";

const [, , url, out, ...rest] = process.argv;

if (!url || !out) {
  console.error(
    "usage: node scripts/screenshot.mjs <url> <out.png> [--full] [--width=N] [--height=N]",
  );
  process.exit(1);
}

function flag(name, fallback) {
  const found = rest.find((item) => item.startsWith(`--${name}=`));
  return found ? Number(found.split("=")[1]) : fallback;
}

const width = flag("width", 1366);
const height = flag("height", 768);

const browser = await chromium.launch();
const page = await browser.newPage({
  viewport: { width, height },
  deviceScaleFactor: 1,
});

const errors = [];
page.on("console", (message) => {
  if (message.type() === "error") errors.push(message.text());
});
page.on("pageerror", (error) => errors.push(String(error)));

const response = await page.goto(url, { waitUntil: "networkidle" });
await page.screenshot({ path: out, fullPage: rest.includes("--full") });
await browser.close();

console.log(`status: ${response ? response.status() : "no response"}`);
console.log(`size:   ${width} by ${height}`);
console.log(`saved:  ${out}`);
console.log(errors.length ? `console errors:\n${errors.join("\n")}` : "console errors: none");

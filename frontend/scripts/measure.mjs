/*
  Prints the real position and size of the shell parts, so they can be
  checked against the numbers in the Figma frames instead of judged by eye.

  Usage: node scripts/measure.mjs [url] [--width=1366] [--height=768]
*/
import { chromium } from "playwright";

const [, , urlArg, ...rest] = process.argv;
const url = urlArg ?? "http://localhost:3000/saved-games";

function flag(name, fallback) {
  const found = rest.find((item) => item.startsWith(`--${name}=`));
  return found ? Number(found.split("=")[1]) : fallback;
}

const browser = await chromium.launch();
const page = await browser.newPage({
  viewport: { width: flag("width", 1366), height: flag("height", 768) },
  deviceScaleFactor: 1,
});
await page.goto(url, { waitUntil: "networkidle" });

const result = await page.evaluate(() => {
  const box = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return {
      x: Math.round(r.x),
      y: Math.round(r.y),
      w: Math.round(r.width),
      h: Math.round(r.height),
    };
  };
  const nav = document.querySelector("nav");
  return {
    sidebar: box(nav ? nav.parentElement : null),
    logo: box(document.querySelector("img")),
    navRows: [...document.querySelectorAll("nav a")].map((el) => ({
      label: (el.textContent ?? "").trim(),
      ...box(el),
    })),
    note: box(nav ? nav.nextElementSibling : null),
    main: box(document.querySelector("main")),
    pageCard: box(document.querySelector("main h1")?.parentElement ?? null),
    columnLeft: box(document.querySelector("main aside")?.previousElementSibling ?? null),
    columnRight: box(document.querySelector("main aside")),
    dropzone: box(document.querySelector("main label")),
    pageTitle: box(document.querySelector("h1")),
    pageSubtitle: box(document.querySelector("h1 + p")),
    headerAction: box(document.querySelector("header button, header a")),
  };
});

console.log(JSON.stringify(result, null, 2));
await browser.close();

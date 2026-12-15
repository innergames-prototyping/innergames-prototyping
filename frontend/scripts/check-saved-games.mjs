/*
  Walks the saved games screen with games on it, in a real browser.

  Usage: node scripts/check-saved-games.mjs
*/
import { chromium } from "playwright";

const base = "http://localhost:3000";

let failures = 0;
function report(label, ok, detail = "") {
  if (!ok) failures += 1;
  console.log(`${ok ? "ok  " : "FAIL"} ${label}${detail ? `   ${detail}` : ""}`);
}

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1366, height: 768 } });

const consoleErrors = [];
page.on("console", (m) => {
  if (m.type() === "error") consoleErrors.push(m.text());
});
page.on("pageerror", (e) => consoleErrors.push(String(e)));

await page.goto(`${base}/saved-games`, { waitUntil: "networkidle" });

console.log("the page itself");

report(
  "the title is the one on the frame",
  (await page.getByRole("heading", { level: 1 }).textContent()) === "Saved games",
);
report(
  "the subtitle counts the games in words, as the frame writes it",
  await page
    .getByText("Two games prepared. Open one to read its playtime review.")
    .isVisible(),
);
report(
  "the sidebar lights Saved games",
  await page
    .locator('nav a[aria-current="page"]')
    .evaluate((el) => el.textContent.trim() === "Saved games"),
);
report(
  "Import a game goes to the import screen",
  (await page.getByRole("link", { name: "Import a game" }).last().getAttribute("href")) ===
    "/import",
);

console.log("\nthe list");

const list = page.getByRole("main").getByRole("list").first();
report("the games are a real list, not a stack of boxes", await list.isVisible());
report(
  "with one item per game",
  (await list.getByRole("listitem").count()) === 2,
  `${await list.getByRole("listitem").count()} items`,
);
report(
  "each game name is a heading, so you can jump between games",
  (await list.getByRole("heading", { level: 2 }).count()) === 2,
);

const rowOne = list.getByRole("listitem").first();
const rowTwo = list.getByRole("listitem").nth(1);

report(
  "the reviewed game sums up its review on one line",
  (await rowOne.textContent())?.includes("Last review XX min, XX% inside one lesson"),
);
report(
  "the game that has not been run says exactly that",
  (await rowTwo.textContent())?.includes("Not run yet"),
);
report(
  "the reviewed game carries no status tag, because its own line says more",
  !(await rowOne.textContent())?.includes("Not reviewed"),
);
report(
  "the game with no review carries the one tag Version 5 draws",
  (await rowTwo.textContent())?.includes("Not reviewed"),
);

console.log("\nthe way in");

const openLinks = page.getByRole("link", { name: /^Open/ });
report("one Open per row", (await openLinks.count()) === 2);
report(
  "the first names its own game, so two Open links are not identical",
  /Open\s+KansenKeren/.test(await openLinks.first().getAttribute("aria-label") ?? (await openLinks.first().textContent())),
  await openLinks.first().textContent(),
);
report(
  "and points at that game's review",
  (await openLinks.first().getAttribute("href")) === "/runs/kansenkeren/results",
);
report(
  "the second points at the other game's review",
  (await openLinks.nth(1).getAttribute("href")) === "/runs/sociality/results",
);
report(
  "only the button is a link, so a row click never does something unexpected",
  (await rowOne.locator("a").count()) === 1,
);

console.log("\nthe side panel");

const aside = page.getByRole("complementary", { name: "Last review" });
report("the panel is an aside with a name", await aside.isVisible());
report("it names which game the numbers belong to", (await aside.textContent())?.includes("KansenKeren"));
report("typical playtime is a placeholder", (await aside.textContent())?.includes("XX min"));
report("so is the share inside one lesson", (await aside.textContent())?.includes("XX%"));
report(
  "the note under the list says the values are not real yet",
  await page.getByText("Values are placeholders until the group output is connected.").isVisible(),
);

console.log("\nkeyboard order");

await page.keyboard.press("Tab");
const order = [];
for (let i = 0; i < 7; i += 1) {
  order.push(
    await page.evaluate(() => {
      const el = document.activeElement;
      if (!el) return "none";
      const name = (el.getAttribute("aria-label") ?? el.textContent ?? "").trim();
      return `${el.tagName.toLowerCase()} ${name.slice(0, 28)}`;
    }),
  );
  await page.keyboard.press("Tab");
}
for (const line of order) console.log(`  ${line}`);
report(
  "the Open links come after the sidebar and the header action",
  order[4].includes("Import a game") &&
    order[5].includes("Open") &&
    order[6].includes("Open"),
);

console.log("\nOpen really opens");

await page.getByRole("link", { name: /Open\s+KansenKeren/ }).click();
await page.waitForURL("**/runs/kansenkeren/results");
/*
  The review route has a loading.tsx, so the address changes while the
  waiting screen is still up. Wait for a heading that only the finished
  screen has, or this reads the loading screen's instead.
*/
await page.getByRole("heading", { level: 1, name: "KansenKeren" }).waitFor();
report(
  "it lands on that game's review",
  (await page.getByRole("heading", { level: 1 }).textContent()) === "KansenKeren",
);

console.log("\nheading order");

await page.goto(`${base}/saved-games`, { waitUntil: "networkidle" });
const headings = await page
  .locator("h1, h2, h3, h4")
  .evaluateAll((els) => els.map((el) => Number(el.tagName.slice(1))));
let orderOk = true;
for (let i = 1; i < headings.length; i += 1) {
  if (headings[i] > headings[i - 1] + 1) orderOk = false;
}
report("no heading level is skipped down the page", orderOk, headings.join(" "));

console.log("\nwidth");

for (const width of [1280, 1366, 1600]) {
  await page.setViewportSize({ width, height: 768 });
  await page.goto(`${base}/saved-games`, { waitUntil: "networkidle" });
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
  );
  report(`no sideways scrollbar at ${width}`, !overflow);
}

console.log(`\nconsole errors: ${consoleErrors.length}`);
for (const e of consoleErrors) console.log(`  ${e}`);

await browser.close();

console.log(failures === 0 ? "\nall checks passed" : `\n${failures} CHECK(S) FAILED`);
process.exit(failures === 0 && consoleErrors.length === 0 ? 0 : 1);

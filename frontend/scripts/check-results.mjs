/*
  Walks the results screen the way a designer would, in a real browser.

  Everything here is done by pressing and typing, not by reading the code.
  The keyboard part matters most: a row of tabs that only works with a mouse
  is a row of tabs that half the people who need it cannot use, and that is
  not visible in a screenshot.

  Usage: node scripts/check-results.mjs
*/
import { chromium } from "playwright";

const base = "http://localhost:3000";
const resultsPath = "/runs/kansenkeren/results";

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

await page.goto(`${base}${resultsPath}`, { waitUntil: "networkidle" });

console.log("the page itself");

report(
  "the title is the game name, as the frame has it",
  (await page.getByRole("heading", { level: 1 }).textContent()) === "KansenKeren",
);
report(
  "the subtitle asks the question the product exists to answer",
  await page
    .getByText("Can one session finish inside one lesson, about one hour?")
    .isVisible(),
);
report(
  "exactly one h1 on the page",
  (await page.getByRole("heading", { level: 1 }).count()) === 1,
);
report(
  "the sidebar lights Saved games, as node 459:241 does",
  await page
    .locator('nav a[aria-current="page"]')
    .evaluate((el) => el.textContent.trim() === "Saved games"),
);

console.log("\nthe player filter");

const players = page.getByRole("group", { name: "Player count" });
report("the chips are grouped and the group is named", await players.isVisible());
report(
  "one chip per player count the run covers",
  (await players.getByRole("button").count()) === 3,
  `${await players.getByRole("button").count()} chips`,
);
report(
  "four players is the one selected, as the frame shows",
  (await players.getByRole("button", { name: "4", exact: true }).getAttribute("aria-pressed")) ===
    "true",
);

const urlBefore = page.url();
await players.getByRole("button", { name: "2", exact: true }).click();
report(
  "pressing another count moves the selection",
  (await players.getByRole("button", { name: "2", exact: true }).getAttribute("aria-pressed")) ===
    "true",
);
report(
  "and unselects the one before it, so only one is on",
  (await players.getByRole("button", { name: "4", exact: true }).getAttribute("aria-pressed")) ===
    "false",
);
report(
  "the address does not change, because the choice is held on the page",
  page.url() === urlBefore,
);
await players.getByRole("button", { name: "4", exact: true }).click();

console.log("\nthe variant chips, which are drawn but not wired");

const variant = page.getByRole("group", { name: /Rules variant/ });
const variantA = variant.getByRole("button", { name: "A", exact: true });
report(
  "A and B are both marked unavailable",
  (await variantA.getAttribute("aria-disabled")) === "true" &&
    (await variant.getByRole("button", { name: "B", exact: true }).getAttribute("aria-disabled")) ===
      "true",
);
report(
  "they stay in the tab order, so a keyboard can find out why",
  await variantA.evaluate((el) => el.tabIndex >= 0 && !el.disabled),
);
report(
  "the group says what is missing rather than leaving it a mystery",
  (await variant.getAttribute("aria-label"))?.includes("not built yet"),
);

console.log("\nthe three headline numbers");

/*
  Scoped to the metric slots on purpose. "Inside one lesson" is also a column
  heading in the chart's hidden table view, so a plain text search finds two
  elements and refuses to choose. CSS module class names carry the component
  file name, which is what this leans on.
*/
const metricSlots = page.locator('[class*="MetricSlot-module"]');
async function slotText(label) {
  return metricSlots.filter({ hasText: label }).first().textContent();
}
report(
  "typical playtime renders the placeholder, because nothing is measured",
  (await slotText("Typical playtime"))?.includes("XX min"),
);
report("inside one lesson renders a percentage placeholder", (await slotText("Inside one lesson"))?.includes("XX%"));
report("the verdict slot has a source line under it", (await slotText("Verdict"))?.includes("long, on target or short"));

console.log("\nthe tabs");

const tabs = page.getByRole("tab");
report("five views, as the frame has", (await tabs.count()) === 5);
report(
  "the row is a real tablist with a name",
  (await page.getByRole("tablist").getAttribute("aria-label")) === "Result views",
);

async function selectedTab() {
  return page.getByRole("tab", { selected: true }).textContent();
}
async function focusedText() {
  return page.evaluate(() => document.activeElement?.textContent?.trim() ?? "");
}
async function tabIndexes() {
  return page.getByRole("tab").evaluateAll((els) => els.map((el) => el.tabIndex));
}

report("Overview is the view you land on", (await selectedTab()) === "Overview");
report(
  "only the selected tab is in the tab order, so Tab does not walk all five",
  JSON.stringify(await tabIndexes()) === JSON.stringify([0, -1, -1, -1, -1]),
  JSON.stringify(await tabIndexes()),
);

const panel = page.getByRole("tabpanel");
report(
  "the panel is named by the tab that opened it",
  (await panel.getAttribute("aria-labelledby")) ===
    (await page.getByRole("tab", { selected: true }).getAttribute("id")),
);
report(
  "and the tab points back at the panel",
  (await page.getByRole("tab", { selected: true }).getAttribute("aria-controls")) ===
    (await panel.getAttribute("id")),
);
report("the panel can take focus, since it holds no control of its own", (await panel.getAttribute("tabindex")) === "0");

await tabs.first().focus();
await page.keyboard.press("ArrowRight");
report("right arrow moves to the next view", (await selectedTab()) === "Playtime");
report("and focus goes with it", (await focusedText()) === "Playtime");

await page.keyboard.press("End");
report("End jumps to the last view", (await selectedTab()) === "Outcome");

await page.keyboard.press("ArrowRight");
report("right arrow from the last view wraps to the first", (await selectedTab()) === "Overview");

await page.keyboard.press("ArrowLeft");
report("left arrow from the first view wraps to the last", (await selectedTab()) === "Outcome");

await page.keyboard.press("Home");
report("Home jumps back to the first view", (await selectedTab()) === "Overview");
report("focus follows Home too", (await focusedText()) === "Overview");

console.log("\noverview: the session time chart");

report("the vertical axis is named", await page.getByText("Session time (min)").isVisible());
report(
  "with no numbers, the chart says so instead of drawing nothing",
  await page.getByText("No session times yet.").isVisible(),
);
report(
  "the table view is there for a screen reader, carrying the same values",
  (await page.getByRole("table", { name: "Typical session time for each game" }).count()) === 1,
);
report(
  "one row per saved game in that table",
  (await page
    .getByRole("table", { name: "Typical session time for each game" })
    .locator("tbody tr")
    .count()) === 2,
);

const band = page.getByRole("button", { name: /typical session/ }).first();
report(
  "each bar is a button whose name already carries its numbers",
  (await band.getAttribute("aria-label"))?.includes("inside one lesson"),
);
await band.hover();
report(
  "hovering a bar opens its tooltip",
  await page.getByText("XX min typical session").isVisible(),
);
await page.mouse.move(0, 0);

console.log("\nplaytime: the range table");

await page.getByRole("tab", { name: "Playtime" }).click();
const table = page.getByRole("tabpanel").getByRole("table");
report(
  "five columns, as the frame draws",
  (await table.locator("thead th").count()) === 5,
);
report(
  "the first column is the player count",
  (await table.locator("thead th").first().textContent()) === "Players",
);
report(
  "one row per player count",
  (await table.locator("tbody tr").count()) === 3,
  `${await table.locator("tbody tr").count()} rows`,
);
report(
  "each row is headed by its player count, so cells are not loose numbers",
  (await table.locator("tbody tr").first().locator("th").textContent()) === "2 players",
);
report(
  "the note says what the short and long ends are",
  await page.getByText("Short end and long end are the spread").isVisible(),
);

console.log("\nassumptions: what the estimate rests on");

await page.getByRole("tab", { name: "Assumptions" }).click();
const bullets = page.getByRole("tabpanel").getByRole("listitem");
report("six lines, as the frame lists", (await bullets.count()) === 6, `${await bullets.count()} lines`);
report(
  "the timing source is named as assumed, not measured",
  await page.getByText("Timing source: assumed, not measured").isVisible(),
);
report(
  "and the warning spells out what that costs",
  await page.getByText("Every duration is assumed").isVisible(),
);
report(
  "the open questions line reads as a count out of a total",
  await page.getByText("Rules questions still open: 0 of XX").isVisible(),
);

console.log("\ndetails: behind this result");

await page.getByRole("tab", { name: "Details" }).click();
const detailPanel = page.getByRole("tabpanel");
report(
  "six name and value pairs",
  (await detailPanel.locator("dt").count()) === 6 &&
    (await detailPanel.locator("dd").count()) === 6,
);
report(
  "the clock is written as what it is, not as the backend's setting name",
  await detailPanel.getByText("middle of three").isVisible(),
);
report(
  "the checks row is a placeholder, because no such field exists yet",
  await detailPanel.getByText("XX of XX").isVisible(),
);

console.log("\noutcome: how the game ends");

await page.getByRole("tab", { name: "Outcome" }).click();
const outcomePanel = page.getByRole("tabpanel");
report(
  "this game is competitive, so the team slot says the question does not apply",
  (await outcomePanel
    .getByText("Team finished", { exact: true })
    .locator("xpath=..")
    .textContent())?.includes("not applicable for this game"),
);
report(
  "the tied games slot does apply, so it shows a number placeholder",
  (await outcomePanel
    .getByText("Tied games", { exact: true })
    .locator("xpath=..")
    .textContent())?.includes("XX%"),
);
report(
  "the seat fairness line names the fair share next to the measured one",
  await outcomePanel.getByText(/^Seat XX wins XX% of games, fair share is XX%$/).isVisible(),
);
report(
  "and the role line reads the same way",
  await outcomePanel.getByText(/^Role XX wins XX% of games, fair share is XX%$/).isVisible(),
);
report(
  "the pieces card is there and says it still needs confirming",
  await outcomePanel.getByText("Needs confirming with the group.").isVisible(),
);

console.log("\nwhere the screen sends you next");

report(
  "Back to saved games goes to the saved games screen",
  (await page.getByRole("link", { name: "Back to saved games" }).getAttribute("href")) ===
    "/saved-games",
);
report(
  "Import another game goes to the import screen",
  (await page.getByRole("link", { name: "Import another game" }).getAttribute("href")) === "/import",
);

console.log("\nheading order");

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
  await page.goto(`${base}${resultsPath}`, { waitUntil: "networkidle" });
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
  );
  report(`no sideways scrollbar at ${width}`, !overflow);
}

console.log("\nthe component sheet, which now carries these components too");

await page.setViewportSize({ width: 1366, height: 768 });
await page.goto(`${base}/components`, { waitUntil: "networkidle" });
report("the sheet still loads", (await page.getByRole("heading", { level: 1 }).textContent()) === "Component sheet");
report(
  "the chart on the sheet draws bars, because it is given invented numbers",
  (await page.locator('[class*="bar"]').count()) >= 3,
);
report(
  "and the card says on its face that those numbers are made up",
  await page.getByText("made up numbers, this sheet only").isVisible(),
);

console.log(`\nconsole errors: ${consoleErrors.length}`);
for (const e of consoleErrors) console.log(`  ${e}`);

await browser.close();

console.log(failures === 0 ? "\nall checks passed" : `\n${failures} CHECK(S) FAILED`);
process.exit(failures === 0 && consoleErrors.length === 0 ? 0 : 1);

/*
  Walks every path the Version 5 prototype offers, including the one a
  designer takes who skips the introduction, and then walks off the path on
  purpose to see what the app does.

  Usage: node scripts/check-paths.mjs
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
  /* The error page logs on purpose. That one is expected, not a fault. */
  const text = m.text();
  /*
    Two kinds of console error are asked for by this script and are not
    faults: the error page logs on purpose, and the browser reports every
    404 response, which is exactly what half of these checks go looking
    for.
  */
  if (
    m.type() === "error" &&
    !text.includes("A screen failed to render") &&
    !text.includes("404 (Not Found)") &&
    /*
      Next's own dev instrumentation times each server component with
      performance.measure, and on a 404 the run layout's start mark is never
      written, so the measure gets a negative timestamp and the browser
      refuses it. It comes from the framework, only in dev, and a production
      run of these same URLs reports zero console errors.
    */
    !text.includes("cannot have a negative time stamp")
  ) {
    consoleErrors.push(text);
  }
});
page.on("pageerror", (e) => {
  /* Same framework measure error as above, which arrives as a page error. */
  if (!String(e).includes("cannot have a negative time stamp")) {
    consoleErrors.push(String(e));
  }
});

/*
  Click a link inside the page, not in the sidebar, and wait for the address
  to become what we expect.

  Two traps here, both met before in this project:

  The sidebar carries links with the same words as the page does, so every
  click is scoped to main. Otherwise Playwright finds two "Import a game"
  links and refuses to guess.

  These moves are client side, so the browser never fires a load event.
  Reading page.url() straight after the click reads the OLD address and
  reports a failure that is not there. waitForURL waits for the move itself.
*/
async function follow(name, expected) {
  await page.getByRole("main").getByRole("link", { name, exact: true }).click();
  try {
    await page.waitForURL(`**${expected}`, { timeout: 5000 });
    /*
      The address changing is not the same as the screen being there. Two
      of these routes have a loading file, so the first thing drawn after
      the move is the waiting state. Settling the network waits for the
      real one.
    */
    await page.waitForLoadState("networkidle");
  } catch {
    /* fall through: the assertion below reports where it really went */
  }
  return new URL(page.url()).pathname;
}

console.log("the skip path, which is the shortest way to a review");

await page.goto(base, { waitUntil: "networkidle" });
report(
  "the welcome screen offers a way past itself",
  await page.getByRole("link", { name: "Skip", exact: true }).isVisible(),
);
report("Skip goes to saved games", (await follow("Skip", "/saved-games")) === "/saved-games");
/*
  The address changing and the waiting state going are two different
  moments. Wait for something only the finished screen has.
*/
await page.getByRole("main").getByRole("listitem").first().waitFor();
report(
  "and the list is there, not the empty screen",
  (await page.getByRole("main").getByRole("listitem").count()) === 2,
);
report(
  "Open goes straight to that game's review",
  (await follow("Open KansenKeren", "/runs/kansenkeren/results")) ===
    "/runs/kansenkeren/results",
);
await page.getByRole("heading", { level: 1, name: "KansenKeren" }).waitFor();
report(
  "which is the review for the game that was opened",
  (await page.getByRole("heading", { level: 1 }).textContent()) === "KansenKeren",
);
report(
  "and Back to saved games closes the loop",
  (await follow("Back to saved games", "/saved-games")) === "/saved-games",
);

console.log("\nthe other two ways out of the welcome screen");

await page.goto(base, { waitUntil: "networkidle" });
report(
  "Get started goes to saved games",
  (await follow("Get started", "/saved-games")) === "/saved-games",
);

await page.goto(base, { waitUntil: "networkidle" });
report(
  "Import a game goes to the import screen",
  (await follow("Import a game", "/import")) === "/import",
);
report(
  "and Back to saved games returns from it",
  (await follow("Back to saved games", "/saved-games")) === "/saved-games",
);

console.log("\nthe long way round, through a real run");

await page.goto(`${base}/import`, { waitUntil: "networkidle" });
await page.locator("#import-files").setInputFiles({
  name: "rulebook.pdf",
  mimeType: "application/pdf",
  buffer: Buffer.alloc(2048, 1),
});
await page.getByRole("heading", { name: "Files added" }).waitFor();
await page.getByRole("button", { name: "Start the review" }).click();
await page.waitForURL(/\/runs\/[^/]+$/);
const runPath = new URL(page.url()).pathname;
report("starting a review lands on the progress screen", /^\/runs\/[^/]+$/.test(runPath));
await page.getByRole("link", { name: "View results" }).waitFor({ timeout: 20000 });
report(
  "View results becomes a link once the run is done",
  (await follow("View results", `${runPath}/results`)) === `${runPath}/results`,
);

console.log("\noff the path: an address that is not a page");

let response = await page.goto(`${base}/not-a-page`, { waitUntil: "networkidle" });
report("the server says 404, not 200", response?.status() === 404, `status ${response?.status()}`);
report(
  "and the page says so in words",
  await page.getByRole("heading", { name: "That page is not here" }).isVisible(),
);
report(
  "the sidebar is still there, so it is not a dead end",
  await page.getByRole("navigation").isVisible(),
);
report(
  "and there is a way on",
  (await page.getByRole("link", { name: "Go to saved games" }).getAttribute("href")) ===
    "/saved-games",
);

console.log("\noff the path: a run that does not exist");

response = await page.goto(`${base}/runs/not-a-run`, { waitUntil: "networkidle" });
report("the progress screen for it is a 404", response?.status() === 404, `status ${response?.status()}`);
response = await page.goto(`${base}/runs/not-a-run/results`, { waitUntil: "networkidle" });
report(
  "so is the review screen for it, even though that route streams",
  response?.status() === 404,
  `status ${response?.status()}`,
);
report(
  "both land on the same page, so there is one thing to learn, not two",
  await page.getByRole("heading", { name: "That page is not here" }).isVisible(),
);

console.log("\noff the path: a review asked for before the run has finished");

await page.goto(`${base}/import`, { waitUntil: "networkidle" });
await page.locator("#import-files").setInputFiles({
  name: "rulebook.pdf",
  mimeType: "application/pdf",
  buffer: Buffer.alloc(2048, 1),
});
await page.getByRole("heading", { name: "Files added" }).waitFor();
await page.getByRole("button", { name: "Start the review" }).click();
await page.waitForURL(/\/runs\/[^/]+$/);
const freshRun = new URL(page.url()).pathname;
await page.goto(`${base}${freshRun}/results`, { waitUntil: "networkidle" });
report(
  "it says the review is not finished rather than drawing XX everywhere",
  await page.getByRole("heading", { name: "This review has not finished" }).isVisible(),
);
report(
  "and sends you to the screen that shows how far it has got",
  (await page.getByRole("link", { name: "See how far it has got" }).getAttribute("href")) ===
    freshRun,
);

console.log("\nevery missing state keeps the frame");

for (const url of ["/not-a-page", "/runs/not-a-run"]) {
  await page.goto(`${base}${url}`, { waitUntil: "networkidle" });
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
  );
  report(`no sideways scrollbar on ${url}`, !overflow);
  report(
    `one h1 on ${url}`,
    (await page.getByRole("heading", { level: 1 }).count()) === 1,
  );
  report(
    `the skip link is still the first tab stop on ${url}`,
    await page.evaluate(async () => {
      const first = document.querySelector("a");
      return first?.textContent?.trim() === "Skip to main content";
    }),
  );
}

console.log(`\nconsole errors: ${consoleErrors.length}`);
for (const e of consoleErrors) console.log(`  ${e}`);

await browser.close();

console.log(failures === 0 ? "\nall checks passed" : `\n${failures} CHECK(S) FAILED`);
process.exit(failures === 0 && consoleErrors.length === 0 ? 0 : 1);

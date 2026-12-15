/*
  Walks the import flow the way a designer would, in a real browser, and
  reports what actually happened at each step.

  Everything here is done by pressing things, not by reading the code. The
  file input is given real temporary files, so the names and sizes on screen
  come from real files on disk.

  Usage: node scripts/check-import.mjs
*/
import { chromium } from "playwright";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const base = "http://localhost:3000";

/* Three real files, so the card shows real names and real sizes. */
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "import-check-"));
const files = [
  { name: "rulebook.pdf", bytes: 3200 },
  { name: "board.png", bytes: 1600 },
  { name: "cards.pdf", bytes: 900 },
].map((f) => {
  const full = path.join(dir, f.name);
  fs.writeFileSync(full, Buffer.alloc(f.bytes, 1));
  return full;
});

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

console.log("import screen");
await page.goto(`${base}/import`, { waitUntil: "networkidle" });

report(
  "the page title is the one on the frame",
  (await page.getByRole("heading", { level: 1 }).textContent()) === "Import a game",
);

const startButton = page.getByRole("button", { name: "Start the review" });
report(
  "with no files, Start the review is unavailable but still reachable",
  (await startButton.getAttribute("aria-disabled")) === "true",
);
report(
  "it stays in the tab order, so a keyboard can find it",
  await startButton.evaluate((el) => el.tabIndex >= 0 && !el.disabled),
);
report(
  "the reason is on the screen, not only in the markup",
  await page.getByText("Add at least one file first.").isVisible(),
);
report(
  "the import panel marks step one, the step you are on",
  (await page.locator("li[aria-current='step']").textContent())?.includes("Add the game files"),
);
report(
  "the files added card is not drawn when there is nothing in it",
  (await page.getByRole("heading", { name: "Files added" }).count()) === 0,
);

console.log("\nchoosing files");
await page.locator("#import-files").setInputFiles(files);
await page.getByRole("heading", { name: "Files added" }).waitFor();

/*
  The second span in a row is the file name. The first is the type tile and
  the third is the size. A plain "li span" also catches the hidden file name
  inside the Remove button, which is the whole point of that hidden text, so
  it has to be the direct child by position.
*/
const rowNames = await page
  .locator("section:has(h2:text-is('Files added')) li > span:nth-child(2)")
  .allTextContents();
report(
  "all three files are listed, by their real names",
  JSON.stringify(rowNames) === JSON.stringify(["rulebook.pdf", "board.png", "cards.pdf"]),
  rowNames.join(", "),
);

const sizes = await page.getByText(/^\d+ (B|KB|MB)$/).allTextContents();
report("real sizes are shown, not the XX placeholder", sizes.length === 3, sizes.join(", "));

report(
  "Start the review is now available",
  (await startButton.getAttribute("aria-disabled")) === "false",
);

const removeNames = await page.getByRole("button", { name: /^Remove/ }).evaluateAll((els) =>
  els.map((e) => e.textContent.replace(/\u00a0/g, " ").trim()),
);
report(
  "each Remove button names its own file to a screen reader",
  removeNames.length === 3 && removeNames.every((t, i) => t === `Remove ${rowNames[i]}`),
  removeNames.join(" | "),
);

console.log("\npicking the same files again");
await page.locator("#import-files").setInputFiles(files);
await page.waitForTimeout(200);
report(
  "the same three files are not listed twice",
  (await page.getByRole("button", { name: /^Remove/ }).count()) === 3,
);

console.log("\nremoving");
await page.getByRole("button", { name: "Remove board.png" }).click();
await page.waitForTimeout(200);
const afterRemove = await page.getByRole("button", { name: /^Remove/ }).evaluateAll((els) =>
  els.map((e) => e.textContent.replace(/\u00a0/g, " ").trim()),
);
report(
  "the right row went",
  JSON.stringify(afterRemove) === JSON.stringify(["Remove rulebook.pdf", "Remove cards.pdf"]),
  afterRemove.join(" | "),
);
report(
  "focus landed on the row that took its place, not on the body",
  (await page.evaluate(() => document.activeElement?.textContent?.replace(/\u00a0/g, " ").trim())) ===
    "Remove cards.pdf",
);

await page.getByRole("button", { name: "Remove rulebook.pdf" }).click();
await page.getByRole("button", { name: "Remove cards.pdf" }).click();
await page.waitForTimeout(250);
report(
  "removing the last file hides the card",
  (await page.getByRole("heading", { name: "Files added" }).count()) === 0,
);
report(
  "and focus moves to the file input rather than being lost",
  (await page.evaluate(() => document.activeElement?.id)) === "import-files",
);

console.log("\ndragging files over the box");
/*
  A real drag cannot be driven from a script, so the three events a browser
  would fire are dispatched by hand with a DataTransfer holding a file. That
  is as close as this gets, and it still exercises the real handlers.
*/
/*
  Two labels point at the same input, which is the whole design: the dashed
  box and the Choose files button are both ways to reach it. The box is the
  first of the two in the markup.
*/
const zone = page.locator('label[for="import-files"]').first();
const transfer = await page.evaluateHandle(() => {
  const dt = new DataTransfer();
  dt.items.add(new File([new Uint8Array(2048)], "dragged.pdf", { type: "application/pdf" }));
  return dt;
});

await zone.dispatchEvent("dragenter", { dataTransfer: transfer });
await zone.dispatchEvent("dragover", { dataTransfer: transfer });
await page.waitForTimeout(150);

report(
  "the box says to release, as the Figma drag over variant does",
  await page.getByText("Release to add the files").isVisible(),
);
const dragStyle = await zone.evaluate((el) => {
  const s = getComputedStyle(el);
  return { style: s.borderTopStyle, colour: s.borderTopColor, fill: s.backgroundColor };
});
report(
  "the dashed grey line becomes a solid darker orange one",
  dragStyle.style === "solid" && dragStyle.colour === "rgb(201, 66, 24)",
  `${dragStyle.style} ${dragStyle.colour}`,
);
report(
  "and the box fills with the yellow wash, which is a fill and not a line",
  /*
    Figma gives the wash as #ffc85c24. The 24 is the alpha, 36 of 255, which
    is 0.141. Browsers report it rounded, so the alpha is compared as a
    number rather than as a string.
  */
  /^rgba\(255, 200, 92, (0\.14\d*)\)$/.test(dragStyle.fill),
  dragStyle.fill,
);

await zone.dispatchEvent("drop", { dataTransfer: transfer });
await page.getByRole("heading", { name: "Files added" }).waitFor();
report(
  "the dropped file is listed",
  (await page.getByRole("button", { name: "Remove dragged.pdf" }).count()) === 1,
);
report(
  "and the drag over state is cleared again",
  await page.getByText("Drag game files here").isVisible(),
);

await page.getByRole("button", { name: "Remove dragged.pdf" }).click();
await page.waitForTimeout(200);

console.log("\nstarting the review");
await page.locator("#import-files").setInputFiles(files);
await page.getByRole("heading", { name: "Files added" }).waitFor();
await startButton.click();
await page.waitForURL(/\/runs\/[^/]+$/, { timeout: 5000 });
const runPath = new URL(page.url()).pathname;
report("it lands on a run of its own", /^\/runs\/mock-run-\d+$/.test(runPath), runPath);

console.log("\nprocessing screen");
report(
  "the page title is the one on the frame",
  (await page.getByRole("heading", { level: 1 }).textContent()) === "Preparing the review",
);
await page.getByText(/^Step \d of 3,/).waitFor();
const stepLine = await page.getByText(/^Step \d of 3,/).textContent();
/*
  Figma writes "Step 2 of 3, preparing the run". Step 12 changed where the
  second half comes from: it is now the run's own activity, and the run at
  this moment is still reading the files, which the fixed wording could not
  say. The step number and the sentence shape are the frame's; the phrase is
  the run's.
*/
report(
  "the step line is the frame's, with the run's own activity in it",
  stepLine === "Step 2 of 3, reading the files",
  stepLine,
);

const bar = page.getByRole("progressbar");
report("the bar is a progressbar to a screen reader", (await bar.count()) === 1);
const firstValue = await bar.getAttribute("aria-valuenow");
report("and it reports a position", firstValue !== null, `aria-valuenow=${firstValue}`);

const viewResults = page.getByRole("button", { name: "View results" });
report(
  "View results is unavailable while the run is going",
  (await viewResults.getAttribute("aria-disabled")) === "true",
);
report(
  "with the reason next to it",
  await page.getByText("Ready when the review has finished.").isVisible(),
);

report(
  "the sidebar keeps Import a game lit, as the frame does",
  await page
    .locator("nav a[aria-current=\"page\"]")
    .evaluate((el) => el.textContent.trim() === "Import a game"),
);

const currentStep = await page.locator("li[aria-current='step']").textContent();
report("the side panel marks the step being worked on", currentStep?.includes("Prepare the run"), currentStep);

console.log("\nwaiting for the run to finish");
await page.getByRole("link", { name: "View results" }).waitFor({ timeout: 20000 });
report("View results becomes a real link once there is somewhere to go", true);
const doneValue = await bar.getAttribute("aria-valuenow");
report("the bar reaches the end", doneValue === "100", `aria-valuenow=${doneValue}`);
report(
  "the heading stops saying it is still preparing",
  (await page.getByRole("heading", { level: 2 }).first().textContent()) === "Results are ready",
);
const doneStep = await page.getByText(/^Step \d of 3,/).textContent();
report("the step line moves on", doneStep === "Step 3 of 3, reading the review", doneStep);

await page.getByRole("link", { name: "View results" }).click();
await page.waitForURL(/\/results$/, { timeout: 5000 });
report("View results goes to the results route", new URL(page.url()).pathname === `${runPath}/results`);

console.log("\nBack goes where the frame says");
await page.goto(`${base}${runPath}`, { waitUntil: "networkidle" });
await page.getByRole("link", { name: "Back", exact: true }).click();
await page.waitForURL(/\/import$/, { timeout: 5000 });
report("Back returns to the import screen", new URL(page.url()).pathname === "/import");

console.log("\nkeyboard order on the import screen, with files in the list");
await page.setViewportSize({ width: 1366, height: 768 });
await page.goto(`${base}/import`, { waitUntil: "networkidle" });
await page.locator("#import-files").setInputFiles(files);
await page.getByRole("heading", { name: "Files added" }).waitFor();

const order = [];
for (let i = 0; i < 10; i += 1) {
  await page.keyboard.press("Tab");
  const stop = await page.evaluate(() => {
    const el = document.activeElement;
    if (!el || el === document.body) return "body";
    const text = (el.textContent || "").replace(/\u00a0/g, " ").trim();
    return `${el.tagName.toLowerCase()} ${text.slice(0, 28)}`.trim();
  });
  order.push(stop);
  if (stop === "body") break;
}
order.forEach((stop, i) => console.log(`  ${i + 1}. ${stop}`));

report(
  "the file input comes before the Remove buttons, which come before the actions",
  order[4] === "input" &&
    order[5].startsWith("button Remove rulebook.pdf") &&
    order[7].startsWith("button Remove cards.pdf") &&
    order[8].startsWith("button Start the review"),
);
report(
  "the unavailable Start button is still a tab stop",
  order.some((stop) => stop.startsWith("button Start the review")),
);

console.log("\nwidth");
for (const width of [1280, 1366, 1600]) {
  for (const route of ["/import", runPath]) {
    await page.setViewportSize({ width, height: 768 });
    await page.goto(`${base}${route}`, { waitUntil: "networkidle" });
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
    );
    report(`no sideways scrollbar at ${width} on ${route}`, !overflow);
  }
}

console.log(`\nconsole errors: ${consoleErrors.length}`);
for (const e of consoleErrors) console.log(`  ${e}`);

await browser.close();
fs.rmSync(dir, { recursive: true, force: true });

console.log(failures === 0 ? "\nall checks passed" : `\n${failures} CHECK(S) FAILED`);
process.exit(failures === 0 && consoleErrors.length === 0 ? 0 : 1);

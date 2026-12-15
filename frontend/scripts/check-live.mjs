/*
  Proves the live path works: the app really fetches, really maps and really
  handles a missing run, rather than only type checking.

  It runs against scripts/stub-backend.mjs, not against the real service.
  See the note at the top of lib/api/live.ts for what that does and does not
  prove.

  How to run it:

    node scripts/stub-backend.mjs 8099
    NEXT_PUBLIC_USE_MOCK_DATA=false BACKEND_ORIGIN=http://127.0.0.1:8099 npm run dev
    node scripts/check-live.mjs

  Everything it asserts comes from the stub's four runs:

    run-alpha  finished, has a review
    run-beta   finished, wrote no analysis, so the review is a 404
    run-gamma  still running
    run-delta  failed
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

async function statusOf(path) {
  const response = await page.goto(`${base}${path}`, { waitUntil: "networkidle" });
  return response?.status() ?? 0;
}

/* The app must be in live mode, or every check below passes for the wrong reason. */
await page.goto(`${base}/runs/run-gamma`, { waitUntil: "networkidle" });
const mockBanner = await page.getByText("placeholder", { exact: false }).count();
report(
  "the app is running against the backend, not the mock",
  mockBanner === 0,
  mockBanner === 0 ? "" : "a placeholder notice is on the page",
);

/* 1. The saved games screen is built from the run list. */
await page.goto(`${base}/saved-games`, { waitUntil: "networkidle" });
/* Scoped to main: the sidebar and the step panel are lists too. */
const rows = page.getByRole("main").getByRole("list").first().getByRole("listitem");
await rows.first().waitFor();
const names = await rows.allInnerTexts();
const joined = names.join(" | ");
report("the run with a review is named from the review", joined.includes("Alpha"), joined.slice(0, 120));
report("a run with no review is named from its file", joined.includes("beta rules"), "");
/*
  Every one of the stub's four fixed runs, whatever its state. Not an exact
  row count: the upload check further down adds runs to the stub, so a second
  run of this script sees more than four.
*/
const listed = ["Alpha", "beta rules", "gamma rules", "delta rules"].filter(
  (name) => joined.includes(name),
);
report(
  "every run from the backend is listed, finished or not",
  listed.length === 4,
  `${listed.length} of 4, in ${names.length} rows`,
);

/* 2. The review screen reads the headline. */
await page.goto(`${base}/runs/run-alpha/results`, { waitUntil: "networkidle" });
await page.getByRole("heading", { level: 1 }).waitFor();
const title = await page.getByRole("heading", { level: 1 }).innerText();
report("the review screen is titled by the game", title.includes("Alpha"), title);
const main = await page.getByRole("main").innerText();
report("the review shows a number from the backend, not XX", /\b50\b/.test(main), "");
report("the review shows no placeholder notice", !main.includes("placeholder"), "");

/*
  3. A finished run with no analysis. The run is real, so this is not a 404:
  the screen says there is nothing to read. See the note in results/page.tsx.
*/
await page.goto(`${base}/runs/run-beta/results`, { waitUntil: "networkidle" });
const noReview = await page.getByRole("main").innerText();
report("a finished run with no review says so", noReview.includes("no review"), noReview.split("\n")[1] ?? "");

/* 4. A run that does not exist at all. */
report("an unknown run answers 404", (await statusOf("/runs/run-nothing")) === 404, "");

/* 5. A run still going shows the waiting screen, not a review. */
await page.goto(`${base}/runs/run-gamma`, { waitUntil: "networkidle" });
const waiting = await page.getByRole("main").innerText();
report(
  "a running run shows the backend's own activity line",
  waiting.toLowerCase().includes("simulating sessions"),
  waiting.split("\n").find((line) => line.startsWith("Step")) ?? "",
);

/* 6. A failed run says so. */
await page.goto(`${base}/runs/run-delta`, { waitUntil: "networkidle" });
const failed = await page.getByRole("main").innerText();
report("a failed run shows the backend's own reason", failed.includes("rulebook could not be read"), "");

/* 7. Starting a run really uploads and really follows the answer. */
await page.goto(`${base}/import`, { waitUntil: "networkidle" });
await page.locator("#import-files").setInputFiles({
  name: "stub-rules.pdf",
  mimeType: "application/pdf",
  /* Not a real PDF. The stub does not read it; the real backend would. */
  buffer: Buffer.from("%PDF-1.4 stub"),
});
await page.getByRole("button", { name: "Start the review" }).click();
await page.waitForURL("**/runs/run-new-*", { timeout: 10000 }).catch(() => {});
report(
  "starting a run posts the files and follows the backend to the new run",
  /\/runs\/run-new-\d+$/.test(new URL(page.url()).pathname),
  new URL(page.url()).pathname,
);

await browser.close();

console.log("");
console.log(failures === 0 ? "all checks passed" : `${failures} check(s) failed`);
process.exit(failures === 0 ? 0 : 1);

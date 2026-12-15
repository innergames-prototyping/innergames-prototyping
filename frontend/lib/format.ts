/*
  Turns a backend value into the text the wireframe shows.

  The wireframe shows "XX min" and "XX%" everywhere. The backend returns null
  whenever a number is not known. So null renders as the placeholder, and a
  real number renders as itself. Nothing else in the app needs to care.
*/

export const PLACEHOLDER = "XX";

export function formatMinutes(value: number | null): string {
  return `${value === null ? PLACEHOLDER : Math.round(value)} min`;
}

/** The backend gives a share from 0 to 1. The wireframe shows a percentage. */
export function formatShare(value: number | null): string {
  return `${value === null ? PLACEHOLDER : Math.round(value * 100)}%`;
}

export function formatCount(value: number | null): string {
  return value === null ? PLACEHOLDER : String(value);
}

/** The backend verdict is `short`, `on_target` or `long`. */
export function formatVerdict(verdict: string): string {
  if (verdict === "on_target") return "on target";
  if (verdict === "short" || verdict === "long") return verdict;
  return PLACEHOLDER;
}

/**
 * A file size, as the Import screen shows it.
 * The wireframe writes "XX KB", so an unknown size renders the same way.
 */
export function formatFileSize(bytes: number | null): string {
  if (bytes === null) return `${PLACEHOLDER} KB`;
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${Math.round(kb)} KB`;
  return `${(kb / 1024).toFixed(1)} MB`;
}

/**
 * The line above the progress bar: "Step 2 of 3, preparing the run".
 * The step label is lower cased so it reads as part of the sentence, the way
 * the wireframe writes it.
 */
export function formatStepLine(
  stepIndex: number,
  stepCount: number,
  stepLabel: string,
): string {
  return `Step ${stepIndex} of ${stepCount}, ${joinLowercase(stepLabel)}`;
}

/*
  Lowercase a first word so it can sit inside a sentence, without flattening
  anything that was capitalised for a reason.

  Our own step names are plain words, so this never used to matter. Step 12
  put the backend's activity line through here too, and the backend writes
  its own wording: "Reading PDF" must not become "reading pdf". So only a
  word that is otherwise all lowercase loses its capital.
*/
function joinLowercase(text: string): string {
  const [first, ...rest] = text.split(" ");
  if (!first) return text;
  const plain = first.slice(1) === first.slice(1).toLowerCase();
  return [plain ? first.toLowerCase() : first, ...rest].join(" ");
}

/** The one line summary under a game name on the Saved games screen. */
export function formatLastReview(
  typicalPlayMin: number | null,
  insideOneLessonShare: number | null,
  hasReview: boolean,
): string {
  if (!hasReview) return "Not run yet";
  return `Last review ${formatMinutes(typicalPlayMin)}, ${formatShare(
    insideOneLessonShare,
  )} inside one lesson`;
}

/*
  ---------------------------------------------------------------------------
  Step 8. The results screen.
  ---------------------------------------------------------------------------
*/

/*
  What a slot says when the question does not apply to this game.

  Figma writes this out on the outcome frame, node 482:370, and it is worth
  following exactly. A cooperative game has no winning score. Showing a zero,
  or a dash, or "XX" would all read as "we measured this and here it is".
  A sentence saying the question does not apply is the only honest option.
*/
export const NOT_APPLICABLE = "not applicable for this game";

/** "XX of XX", for a count out of a total where either may be unknown. */
export function formatOutOf(value: number | null, total: number | null): string {
  return `${formatCount(value)} of ${formatCount(total)}`;
}

/**
 * The fair share line on the outcome view.
 * "Seat 3 wins XX% of games, fair share is XX%".
 */
export function formatFairLine(
  kind: string,
  name: string | null,
  share: number | null,
  fair: number | null,
): string {
  const who = name === null ? PLACEHOLDER : name;
  return `${kind} ${who} wins ${formatShare(share)} of games, fair share is ${formatShare(
    fair,
  )}`;
}

/**
 * Which clock a number was measured on, in words.
 *
 * The backend's "typical" is the middle of three runs and "sampled" is a
 * single draw. The wireframe writes the first as "middle of three", which
 * says what it is rather than naming the setting.
 */
export function formatClock(clock: string): string {
  if (clock === "typical") return "middle of three";
  if (clock === "sampled") return "one sample";
  return PLACEHOLDER;
}

/** A timestamp as a short date and time, or the placeholder when unknown. */
export function formatWhen(iso: string | null): string {
  if (!iso) return PLACEHOLDER;
  const when = new Date(iso);
  if (Number.isNaN(when.getTime())) return PLACEHOLDER;
  return when.toLocaleString("en-GB", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/*
  ---------------------------------------------------------------------------
  Step 9. The saved games list.
  ---------------------------------------------------------------------------
*/

const SMALL_NUMBERS = [
  "No",
  "One",
  "Two",
  "Three",
  "Four",
  "Five",
  "Six",
  "Seven",
  "Eight",
  "Nine",
  "Ten",
];

/**
 * A small count as a word, for the start of a sentence.
 *
 * Figma writes "Two games prepared" rather than "2 games prepared", and a
 * sentence that opens with a digit reads badly. Past ten the word gets
 * longer than the number it saves, so the digit wins.
 */
export function formatCountInWords(value: number): string {
  return SMALL_NUMBERS[value] ?? String(value);
}

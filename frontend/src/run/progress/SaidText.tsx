/** A span of inline code: one or more backticks, the code, and as many backticks again. */
const CODE_SPAN = /(`+)(?!`)([\s\S]*?[^`])\1(?!`)/g;

/**
 * A line the AI wrote, as the `say` paragraph of the Logbook. Inline code shows as code without
 * its backticks. The rest of Markdown stays text: a first line such as `# Plan` is no heading.
 */
export function SaidText({ text }: { text: string }) {
  const parts: (string | { code: string })[] = [];
  let last = 0;
  for (const match of text.matchAll(CODE_SPAN)) {
    parts.push(text.slice(last, match.index), { code: codeOf(match[2] ?? '') });
    last = match.index + match[0].length;
  }
  parts.push(text.slice(last));
  return (
    <p className="say">
      {parts.map((part, index) =>
        typeof part === 'string' ? part : <code key={index}>{part.code}</code>,
      )}
    </p>
  );
}

/** As CommonMark: one space on both sides of the code is padding, not part of it. */
function codeOf(raw: string): string {
  const isPadded = raw.length > 2 && raw.startsWith(' ') && raw.endsWith(' ') && raw.trim() !== '';
  return isPadded ? raw.slice(1, -1) : raw;
}

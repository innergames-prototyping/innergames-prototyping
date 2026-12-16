/** A piece of a Markdown text: Markdown without tables, or one table. */
export type MarkdownPart =
  { kind: 'text'; text: string } | { kind: 'table'; header: string[]; rows: string[][] };

const ROW = /^\s*\|.*\|\s*$/;
const DIVIDER = /^\s*\|(\s*:?-+:?\s*\|)+\s*$/;

/**
 * Takes the tables out of a Markdown text. react-markdown reads CommonMark, which has no tables,
 * and the run files (D01, D09) have them. A table is a row of cells, a divider and more rows.
 */
export function splitTables(markdown: string): MarkdownPart[] {
  const lines = markdown.split('\n');
  const parts: MarkdownPart[] = [];
  let text: string[] = [];
  let index = 0;
  while (index < lines.length) {
    const tableEnd = findTableEnd(lines, index);
    if (tableEnd === index) {
      text.push(lines[index] ?? '');
      index += 1;
      continue;
    }
    if (text.length > 0) parts.push({ kind: 'text', text: text.join('\n') });
    text = [];
    const [header = [], , ...rows] = lines.slice(index, tableEnd).map(cells);
    parts.push({ kind: 'table', header, rows });
    index = tableEnd;
  }
  if (text.length > 0) parts.push({ kind: 'text', text: text.join('\n') });
  return parts;
}

/** The line after the table that starts at `start`, or `start` when no table starts there. */
function findTableEnd(lines: string[], start: number): number {
  const isTable = ROW.test(lines[start] ?? '') && DIVIDER.test(lines[start + 1] ?? '');
  if (!isTable) return start;
  let end = start + 2;
  while (end < lines.length && ROW.test(lines[end] ?? '')) end += 1;
  return end;
}

function cells(line: string): string[] {
  return line
    .trim()
    .replace(/^\||\|$/g, '')
    .split(/(?<!\\)\|/)
    .map((cell) => cell.trim().replaceAll('\\|', '|'));
}

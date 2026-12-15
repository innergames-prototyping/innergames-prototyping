/**
 * The points where the rules leave a choice, I1..In, from the rules dossier (D01). The API has
 * them only in this Markdown, which a model writes: as a table or as list lines.
 */
import { splitTables, type MarkdownPart } from '../../components/markdownTables';

export type Interpretation = {
  id: string;
  /** The question, or the reading itself when the dossier gives no question. */
  text: string;
  /** The reading the analysis chose, when the dossier gives it apart from the question. */
  reading?: string;
};

type Table = Extract<MarkdownPart, { kind: 'table' }>;

const ID_CELL = /^\**(I\d+)\**$/;
const LIST_LINE = /^\s*(?:[-*+]|\d+\.)?\s*\**(I\d+)\**\s*[.:)–-]\s*(.+)$/;
const TAG = /\s*(?:\[[CLG]\]|\([CLG]\))$/;
const TAG_CELL = /^(?:\[[CLG]\]|[CLG])$/;
const QUESTION_HEADER = /question|topic|point|issue|ambigu/i;
const READING_HEADER = /read|chos|choice|decision|interpretation/i;

/** Every interpretation in the dossier, once, in the order it has them. */
export function readInterpretations(dossier: string): Interpretation[] {
  const found = splitTables(dossier).flatMap((part) =>
    part.kind === 'table' ? fromTable(part) : fromLines(part.text),
  );
  const seen = new Set<string>();
  return found.filter((interpretation) => {
    if (seen.has(interpretation.id)) return false;
    seen.add(interpretation.id);
    return true;
  });
}

function fromLines(text: string): Interpretation[] {
  return text.split('\n').flatMap((line) => {
    const match = LIST_LINE.exec(line);
    if (match === null) return [];
    const [, id = '', rest = ''] = match;
    return [{ id, text: rest.replace(TAG, '').trim() }];
  });
}

function fromTable({ header, rows }: Table): Interpretation[] {
  const question = header.findIndex((cell) => QUESTION_HEADER.test(cell));
  const reading = header.findIndex(
    (cell, column) => column !== question && READING_HEADER.test(cell),
  );
  return rows.flatMap((row) => {
    const idColumn = row.findIndex((cell) => ID_CELL.test(cell));
    const id = ID_CELL.exec(row[idColumn] ?? '')?.[1];
    if (id === undefined) return [];
    if (question >= 0) {
      const readingText = row[reading];
      return [{ id, text: row[question] ?? '', ...(readingText ? { reading: readingText } : {}) }];
    }
    const others = row.filter((cell, column) => column !== idColumn && !TAG_CELL.test(cell));
    const text = row[reading] ?? others.join(' ');
    return [{ id, text }];
  });
}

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
/** A list item, numbered line or heading that starts with an id, maybe in bold. */
const ID_LINE = /^\s*(?:[-*+]|\d+\.|#{1,6})?\s*(\*\*)?(I\d+)\b(.*)$/;
/** What may follow the id: a tag, a separator, or the end of the bold. Prose has none. */
const AFTER_ID = /^\s*(?:\[[CLG]\])?\s*(?:[.:)–—-]\s*)?/;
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
    const match = ID_LINE.exec(line);
    if (match === null) return [];
    const [, bold, id = '', after = ''] = match;
    const lead = AFTER_ID.exec(after)?.[0] ?? '';
    const rest = after.slice(lead.length);
    const isMarked = lead.trim() !== '' || (bold !== undefined && rest.includes('**'));
    if (!isMarked) return [];
    return [bold === undefined ? { id, text: plain(rest) } : fromBold(id, rest)];
  });
}

/** `**I1 [L] Topic.** Reading`: the bold part is the question. `**I1.** Text` has none. */
function fromBold(id: string, rest: string): Interpretation {
  const end = rest.indexOf('**');
  const topic = plain(rest.slice(0, end));
  const tail = plain(rest.slice(end + 2));
  if (topic === '') return { id, text: tail.replace(AFTER_ID, '') };
  return tail === '' ? { id, text: topic } : { id, text: topic, reading: tail };
}

/** The text without its tag and bold marks. */
function plain(text: string): string {
  return text.replaceAll('**', '').trim().replace(TAG, '').trim();
}

function fromTable({ header, rows }: Table): Interpretation[] {
  const question = header.findIndex((cell) => QUESTION_HEADER.test(cell));
  const reading = header.findIndex(
    (cell, column) => column !== question && READING_HEADER.test(cell),
  );
  // The id is the first cell; tables of cards or items refer to an id in a later column.
  const idColumn = 0;
  return rows.flatMap((row) => {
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

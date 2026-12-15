/** The inputs of one piece while the designer edits it, and the piece they make. */
import {
  fieldLabel,
  formatFieldValue,
  type Component,
  type ComponentKind,
  type FieldValue,
  type KindField,
} from './fieldWords';

/** What the inputs hold, as typed. */
export type PieceForm = { title: string; count: string; values: Record<string, string> };

export type FormResult = { piece: Component; problems: [] } | { piece: null; problems: string[] };

const WHOLE_NUMBER = /^-?\d+$/;
const NUMBER = /^-?\d+(\.\d+)?$/;

export function toForm(piece: Component, kind: ComponentKind | undefined): PieceForm {
  const values: Record<string, string> = {};
  for (const field of kind?.fields ?? []) {
    values[field.name] = formatFieldValue(piece.fields?.[field.name]);
  }
  return { title: piece.title ?? '', count: String(piece.count), values };
}

/** The piece the inputs describe, or what is wrong with them. Keys the form has no input for stay. */
export function fromForm(
  form: PieceForm,
  base: Component,
  kind: ComponentKind | undefined,
): FormResult {
  const problems: string[] = [];
  const count = form.count.trim();
  if (!WHOLE_NUMBER.test(count) || Number(count) < 1) {
    problems.push('The count must be a whole number, 1 or more.');
  }
  const fields: Record<string, FieldValue> = { ...base.fields };
  for (const field of kind?.fields ?? []) {
    const parsed = parseValue(field, form.values[field.name] ?? '');
    if ('problem' in parsed) problems.push(parsed.problem);
    else fields[field.name] = parsed.value;
  }
  if (problems.length > 0) return { piece: null, problems };
  const piece: Component = { ...base, count: Number(count) };
  const title = form.title.trim();
  if (title === '') delete piece.title;
  else piece.title = title;
  if ((kind?.fields ?? []).length > 0) piece.fields = fields;
  return { piece, problems: [] };
}

/** A new piece of a kind: count 1, no name, every field unknown. */
export function newPiece(kind: ComponentKind): Component {
  const fields = kind.fields ?? [];
  if (fields.length === 0) return { kind: kind.id, count: 1 };
  return { kind: kind.id, count: 1, fields: Object.fromEntries(fields.map((f) => [f.name, null])) };
}

type Parsed = { value: FieldValue } | { problem: string };

function parseValue(field: KindField, typed: string): Parsed {
  const text = typed.trim();
  if (text === '') return { value: null };
  const label = fieldLabel(field.name);
  if (field.type === 'integer') {
    return WHOLE_NUMBER.test(text)
      ? { value: Number(text) }
      : { problem: `${label} must be a whole number.` };
  }
  if (field.type === 'list') {
    const items = text.split(',').map((item) => item.trim());
    return {
      value: items.filter(Boolean).map((item) => (NUMBER.test(item) ? Number(item) : item)),
    };
  }
  // An enum takes its value from a list of choices, so it needs no check here.
  return { value: text };
}

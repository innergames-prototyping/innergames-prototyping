/**
 * The format of the component file, `.claude/skills/extract-game-components/export.schema.json`,
 * and the rules `docs/extraction/components-file.md` adds to it. The backend accepts any JSON
 * object at checkpoint A, so this check is the only one before the analysis reads the file.
 */
import type { ComponentsFile } from '../../api/types';
import { fieldLabel } from './fieldWords';

const ID = /^[a-z0-9][a-z0-9_.-]*$/;
const FIELD_TYPES = ['integer', 'string', 'enum', 'list'];

type Values = Record<string, unknown>;
type Declared = { name: string; fields: Map<string, Values> };

/** What is wrong with a component file, in words for the designer. Empty when it fits. */
export function checkComponentsFile(file: unknown): string[] {
  if (!isValues(file)) return ['The component file is not a JSON object.'];
  const problems = extraKeys(file, ['game', 'component_kinds', 'components'], 'The file');
  problems.push(...checkGame(file.game));
  const kinds = Array.isArray(file.component_kinds) ? file.component_kinds : [];
  if (kinds.length === 0) problems.push('The file needs at least one kind of piece.');
  const declared = new Map<string, Declared>();
  kinds.forEach((kind, index) => problems.push(...checkKind(kind, index, declared)));
  if (!Array.isArray(file.components)) return [...problems, 'The file has no list of pieces.'];
  file.components.forEach((piece, index) => problems.push(...checkPiece(piece, index, declared)));
  return problems;
}

/**
 * The file as the format writes it: an optional key that is null is left out. A null in the
 * fields of a piece stays: it means the value is not printed.
 */
export function cleanComponentsFile(file: ComponentsFile): ComponentsFile {
  return {
    game: withoutNulls(file.game),
    component_kinds: file.component_kinds.map((kind) =>
      withoutNulls({ ...kind, fields: kind.fields?.map(withoutNulls) }),
    ),
    components: file.components.map(withoutNulls),
  };
}

function checkGame(game: unknown): string[] {
  if (!isValues(game) || typeof game.title !== 'string') return ['The game needs a title.'];
  const problems = extraKeys(game, ['title', 'credits'], 'The game');
  if (game.credits !== undefined && !isStringList(game.credits)) {
    problems.push('The credits of the game must be a list of texts.');
  }
  return problems;
}

function checkKind(kind: unknown, index: number, declared: Map<string, Declared>): string[] {
  const label = `Kind ${String(index + 1)}`;
  if (!isValues(kind)) return [`${label} is not a kind of piece.`];
  const name = typeof kind.name === 'string' ? kind.name : label;
  const problems = extraKeys(kind, ['id', 'name', 'fields', 'back'], name);
  if (typeof kind.name !== 'string') problems.push(`${label} needs a name.`);
  if (typeof kind.id !== 'string' || !ID.test(kind.id)) {
    problems.push(`${name}: its id may hold only lowercase letters, digits, "_", "." and "-".`);
  } else if (declared.has(kind.id)) {
    problems.push(`${name}: another kind has the same id "${kind.id}".`);
  }
  if (!isOptionalString(kind.back)) problems.push(`${name}: its back must be a text.`);
  const fields = new Map<string, Values>();
  if (kind.fields !== undefined && !Array.isArray(kind.fields)) {
    problems.push(`${name}: its fields must be a list.`);
  }
  for (const field of Array.isArray(kind.fields) ? kind.fields : []) {
    problems.push(...checkField(field, name, fields));
  }
  if (typeof kind.id === 'string') declared.set(kind.id, { name, fields });
  return problems;
}

function checkField(field: unknown, kindName: string, fields: Map<string, Values>): string[] {
  if (!isValues(field) || typeof field.name !== 'string' || !ID.test(field.name)) {
    return [`${kindName}: each field needs a name of lowercase letters, digits, "_", "." and "-".`];
  }
  const label = `${kindName}, field "${fieldLabel(field.name)}"`;
  const problems = extraKeys(field, ['name', 'type', 'enum_values', 'description'], label);
  if (typeof field.type !== 'string' || !FIELD_TYPES.includes(field.type)) {
    problems.push(`${label}: its type must be integer, string, enum or list.`);
  }
  if (typeof field.description !== 'string') problems.push(`${label} needs a description.`);
  if (field.enum_values !== undefined && !isStringList(field.enum_values)) {
    problems.push(`${label}: its choices must be a list of texts.`);
  }
  fields.set(field.name, field);
  return problems;
}

function checkPiece(piece: unknown, index: number, declared: Map<string, Declared>): string[] {
  if (!isValues(piece)) return [`Piece ${String(index + 1)} is not a piece.`];
  const kind = typeof piece.kind === 'string' ? declared.get(piece.kind) : undefined;
  const fallback = `${kind?.name ?? 'Piece'} ${String(index + 1)}`;
  const name = typeof piece.title === 'string' && piece.title !== '' ? piece.title : fallback;
  const problems = extraKeys(piece, ['kind', 'count', 'title', 'fields', 'text', 'back'], name);
  if (!kind) problems.push(`${name}: its kind "${String(piece.kind)}" is not in the file.`);
  if (typeof piece.count !== 'number' || !Number.isInteger(piece.count) || piece.count < 1) {
    problems.push(`${name}: the count must be a whole number, 1 or more.`);
  }
  for (const key of ['title', 'text', 'back']) {
    if (!isOptionalString(piece[key])) problems.push(`${name}: its ${key} must be a text.`);
  }
  if (piece.fields === undefined || piece.fields === null) return problems;
  if (!isValues(piece.fields)) return [...problems, `${name}: its fields must be an object.`];
  for (const [key, value] of Object.entries(piece.fields)) {
    problems.push(...checkValue(name, kind, key, value));
  }
  return problems;
}

function checkValue(name: string, kind: Declared | undefined, key: string, value: unknown) {
  const field = kind?.fields.get(key);
  const label = `${name}: "${fieldLabel(key)}"`;
  if (kind && !field) return [`${label} is not a field of ${kind.name}.`];
  if (value === null || !field) return [];
  if (field.type === 'integer' && !Number.isInteger(value)) {
    return [`${label} must be a whole number.`];
  }
  if (field.type === 'list' && !isList(value)) return [`${label} must be a list.`];
  if (field.type === 'string' && typeof value !== 'string') return [`${label} must be a text.`];
  if (field.type !== 'enum') return [];
  const choices = Array.isArray(field.enum_values) ? field.enum_values : [];
  if (typeof value === 'string' && choices.includes(value)) return [];
  return [`${label} must be one of: ${choices.join(', ')}.`];
}

function extraKeys(values: Values, allowed: string[], name: string): string[] {
  return Object.keys(values)
    .filter((key) => !allowed.includes(key))
    .map((key) => `${name}: "${key}" is not part of the format.`);
}

function withoutNulls<T extends object>(values: T): T {
  const kept = Object.entries(values).filter(([, value]) => value !== null && value !== undefined);
  return Object.fromEntries(kept) as T;
}

function isValues(value: unknown): value is Values {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isOptionalString(value: unknown): boolean {
  return value === undefined || value === null || typeof value === 'string';
}

function isStringList(value: unknown): boolean {
  return Array.isArray(value) && value.every((item) => typeof item === 'string');
}

function isList(value: unknown): boolean {
  return (
    Array.isArray(value) &&
    value.every((item) => typeof item === 'string' || typeof item === 'number')
  );
}

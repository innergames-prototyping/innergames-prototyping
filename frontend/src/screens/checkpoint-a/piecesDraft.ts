/** The designer's corrections to the pieces: what changed, and the file to send. */
import type { ComponentsFile } from '../../api/types';
import {
  fieldLabel,
  formatFieldValue,
  type Component,
  type ComponentKind,
  type FieldValue,
} from './fieldWords';

/** One entry of the component file. `original` is null for an added piece, `current` for a removed one. */
export type PieceDraft = { key: string; original: Component | null; current: Component | null };

export function startPieces(file: ComponentsFile): PieceDraft[] {
  return file.components.map((piece, index) => ({
    key: `piece-${String(index)}`,
    original: piece,
    current: piece,
  }));
}

/** The component file with the corrections in it, pieces in their first order. */
export function correctedFile(file: ComponentsFile, pieces: PieceDraft[]): ComponentsFile {
  const kept = pieces.flatMap((piece) => (piece.current ? [piece.current] : []));
  return { ...file, components: kept };
}

/** True when a piece differs from what the reading delivered. */
export function isChanged(piece: PieceDraft): boolean {
  if (piece.original === null || piece.current === null) return piece.original !== piece.current;
  return !isSamePiece(piece.original, piece.current);
}

/** One line per changed piece, such as "Fire Exit Card: count 1 to 2". */
export function describePieceChanges(file: ComponentsFile, pieces: PieceDraft[]): string[] {
  const kinds = new Map(file.component_kinds.map((kind) => [kind.id, kind]));
  return pieces.filter(isChanged).map((piece) => {
    const shown = piece.original ?? piece.current;
    const kind = shown ? kinds.get(shown.kind) : undefined;
    const name = shown?.title || `A ${kind?.name.toLowerCase() ?? 'piece'}`;
    if (piece.original === null) return `${name}: added`;
    if (piece.current === null) return `${name}: removed`;
    return `${name}: ${differences(piece.original, piece.current, kind).join(', ')}`;
  });
}

function differences(before: Component, after: Component, kind?: ComponentKind): string[] {
  const lines: string[] = [];
  const change = (what: string, from: string, to: string) => {
    if (from !== to) lines.push(`${what} ${from || 'none'} to ${to || 'none'}`);
  };
  change('name', before.title ?? '', after.title ?? '');
  change('count', String(before.count), String(after.count));
  for (const field of kind?.fields ?? []) {
    const label = fieldLabel(field.name).toLowerCase();
    change(label, fieldText(before, field.name), fieldText(after, field.name));
  }
  change('text', before.text ?? '', after.text ?? '');
  change('back', before.back ?? '', after.back ?? '');
  return lines;
}

function isSamePiece(before: Component, after: Component): boolean {
  const keys = new Set([...Object.keys(before.fields ?? {}), ...Object.keys(after.fields ?? {})]);
  return (
    before.kind === after.kind &&
    before.count === after.count &&
    (before.title ?? '') === (after.title ?? '') &&
    (before.text ?? '') === (after.text ?? '') &&
    (before.back ?? '') === (after.back ?? '') &&
    [...keys].every((key) => sameValue(before.fields?.[key], after.fields?.[key]))
  );
}

function sameValue(before: FieldValue | undefined, after: FieldValue | undefined): boolean {
  return JSON.stringify(before ?? null) === JSON.stringify(after ?? null);
}

function fieldText(piece: Component, name: string): string {
  return formatFieldValue(piece.fields?.[name]);
}

/** How many lines of the rules text the designer changed, added or removed. */
export function changedLineCount(before: string, after: string): number {
  if (before === after) return 0;
  let oldLines = before.split('\n');
  let newLines = after.split('\n');
  const start = commonLength(oldLines, newLines);
  oldLines = oldLines.slice(start);
  newLines = newLines.slice(start);
  const end = commonLength([...oldLines].reverse(), [...newLines].reverse());
  oldLines = oldLines.slice(0, oldLines.length - end);
  newLines = newLines.slice(0, newLines.length - end);
  const kept = longestCommonLength(oldLines, newLines);
  return Math.max(oldLines.length - kept, newLines.length - kept);
}

function commonLength(first: string[], second: string[]): number {
  let length = 0;
  while (length < first.length && length < second.length && first[length] === second[length]) {
    length += 1;
  }
  return length;
}

/** The number of lines both texts keep, in order: the longest common subsequence. */
function longestCommonLength(first: string[], second: string[]): number {
  let previous = new Array<number>(second.length + 1).fill(0);
  for (const line of first) {
    const row = [0];
    second.forEach((other, j) => {
      const left = row[j] ?? 0;
      const kept = line === other ? (previous[j] ?? 0) + 1 : (previous[j + 1] ?? 0);
      row.push(Math.max(kept, left));
    });
    previous = row;
  }
  return previous[second.length] ?? 0;
}

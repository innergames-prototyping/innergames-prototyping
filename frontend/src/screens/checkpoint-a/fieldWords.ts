/** Words for the parts of a component file, as the designer reads them. */
import type { ComponentsFile } from '../../api/types';
import { formatCount } from '../../format/format';

export type ComponentKind = ComponentsFile['component_kinds'][number];
export type Component = ComponentsFile['components'][number];
export type KindField = NonNullable<ComponentKind['fields']>[number];
export type FieldValue = NonNullable<Component['fields']>[string];

/** "card_type" as "Card type". */
export function fieldLabel(name: string): string {
  const words = name.replace(/[_.-]+/g, ' ').trim();
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/** A value of a piece as the table shows it. A list joins its items with commas. */
export function formatFieldValue(value: FieldValue | undefined): string {
  if (value === null || value === undefined) return '';
  if (Array.isArray(value)) return value.map(String).join(', ');
  return String(value);
}

/** The name of a piece for a message: its printed title, else its kind and place. */
export function pieceName(piece: Component, kindName: string, position: number): string {
  if (piece.title) return piece.title;
  return `${kindName} ${String(position)}`;
}

/** "1 piece", "51 pieces". */
export function countWords(count: number, one: string, many: string): string {
  return `${formatCount(count)} ${count === 1 ? one : many}`;
}

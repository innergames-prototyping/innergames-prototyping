/** Words for the pictures and files of the reading. */
import type { ActivityFeed } from '../../api/types';
import { formatCount } from '../../format/format';

type Documents = ActivityFeed['documents'];
type ResultFile = ActivityFeed['results'][number];

/** `Cards p. 2` for a page, `Cards` for its survey sheet, else the name of the file. */
export function pictureCaption(documents: Documents, path: string): string {
  for (const document of documents) {
    const page = document.pages.find((one) =>
      [one.image, one.preview, one.outlines, one.rules_outlines].includes(path),
    );
    if (page) return `${document.name} p. ${String(page.number)}`;
    if (document.survey_sheets.some((sheet) => sheet.image === path)) return document.name;
  }
  return (path.split('/').at(-1) ?? path).replace(/\.[^.]+$/, '');
}

/** `components.json · 218 entries`, `rules.md · 905 characters`. */
export function resultChip(file: ResultFile): string {
  const name = file.path.split('/').at(-1) ?? file.path;
  if (file.entries === null) return name;
  const unit = name.endsWith('.md') ? 'characters' : 'entries';
  return `${name} · ${formatCount(file.entries)} ${unit}`;
}

/** A value a reader read, as text. */
export function shownValue(value: unknown): string {
  return typeof value === 'string' ? value : JSON.stringify(value);
}

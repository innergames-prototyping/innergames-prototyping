/**
 * What the activity of the reading adds to the component file: pictures and doubts. The component
 * file has no link to either (`docs/design/README.md`, "Data the screens need"), so a piece gets
 * them only when exactly one design of its kind has its title, or else one of its field values as
 * title (a "Map Tiles" piece with shape "Cross" and a design "Cross"). Nothing is guessed.
 */
import type { ActivityFeed, Design, Flag } from '../../api/types';
import type { Component } from './fieldWords';

/** Something the readers were unsure of, for "Look at these first". */
export type Doubt = { key: string; name: string; line: string; image: string | null };

/** A page of the rulebook. `isFlagged` when the readers were unsure of text on it. */
export type RulebookPage = {
  key: string;
  number: number;
  image: string;
  preview: string;
  isFlagged: boolean;
};

const ATTRIBUTE_WORDS: Record<string, string> = { title: 'name', copies: 'count' };

/** The one design the reading made for this piece, or null. */
export function designOf(feed: ActivityFeed | null, piece: Component): Design | null {
  if (!feed) return null;
  const ofKind = feed.designs.filter((design) => design.kind === piece.kind);
  const byTitle = ofKind.filter((design) => piece.title && design.title === piece.title);
  if (byTitle.length > 0) return onlyOne(byTitle);
  const values = Object.values(piece.fields ?? {}).filter((value) => typeof value === 'string');
  return onlyOne(ofKind.filter((design) => design.title && values.includes(design.title)));
}

function onlyOne(designs: Design[]): Design | null {
  return designs.length === 1 ? (designs[0] ?? null) : null;
}

/** True when the readers disagreed on the design of this piece. */
export function isDisputed(feed: ActivityFeed | null, design: Design | null): boolean {
  if (!feed || !design) return false;
  return (
    design.state === 'disagree' ||
    feed.flags.some((flag) => flag.target === design.id && flag.type === 'conflicts')
  );
}

/** The flags first, then the designs and the rules text the readers disagreed on. */
export function doubtsOf(feed: ActivityFeed): Doubt[] {
  const flagged = new Set(feed.flags.map((flag) => flag.target));
  const doubts = feed.flags.map((flag) => flagDoubt(feed, flag));
  for (const design of feed.designs) {
    if (design.state !== 'disagree' || flagged.has(design.id)) continue;
    const name = design.title ?? 'A piece';
    doubts.push({ key: design.id, name, line: 'Readers disagreed', image: design.image });
  }
  for (const region of feed.regions) {
    if (region.state !== 'disagree' || flagged.has(`region ${String(region.number)}`)) continue;
    doubts.push({
      key: `region ${String(region.number)}`,
      name: rulesName(region.page),
      line: 'Text the readers were unsure of',
      image: region.image,
    });
  }
  return doubts;
}

function flagDoubt(feed: ActivityFeed, flag: Flag): Doubt {
  const line = flag.type === 'conflicts' ? conflictLine(flag.attribute) : flag.text;
  const doubt = { key: flag.id, line, image: flag.image };
  const design = feed.designs.find((d) => d.id === flag.target);
  if (design) return { ...doubt, name: design.title ?? 'A piece', image: design.image };
  const region = feed.regions.find((r) => `region ${String(r.number)}` === flag.target);
  if (region) return { ...doubt, name: rulesName(region.page), image: region.image };
  const kind = feed.kinds.find((k) => k.id === flag.target);
  if (kind) return { ...doubt, name: kind.name, image: kind.image };
  return { ...doubt, name: 'The reading' };
}

function conflictLine(attribute: string | null): string {
  if (attribute === null) return 'Readers disagreed';
  return `Readers disagreed on the ${ATTRIBUTE_WORDS[attribute] ?? attribute.replace(/_/g, ' ')}`;
}

function rulesName(page: number | null): string {
  return page === null ? 'Rules' : `Rules, page ${String(page)}`;
}

/** The pages of the documents the rules text was read from. */
export function rulebookPages(feed: ActivityFeed): RulebookPage[] {
  const flaggedRegions = new Set(feed.flags.map((flag) => flag.target));
  return feed.documents.flatMap((document) => {
    const regions = feed.regions.filter((region) => region.document === document.name);
    if (regions.length === 0) return [];
    return document.pages.map((page) => ({
      key: `${document.name} ${String(page.number)}`,
      number: page.number,
      image: page.image,
      preview: page.preview ?? page.image,
      isFlagged: regions.some(
        (region) =>
          region.page === page.number &&
          (region.state === 'disagree' || flaggedRegions.has(`region ${String(region.number)}`)),
      ),
    }));
  });
}

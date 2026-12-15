/** What checkpoint A sends: only the files the designer changed, and only when they fit. */
import type { ComponentsFile } from '../../api/types';
import { checkComponentsFile, cleanComponentsFile } from './componentsFormat';
import {
  changedLineCount,
  correctedFile,
  describePieceChanges,
  isChanged,
  type PieceDraft,
} from './piecesDraft';
import { formatCountOf } from '../../format/format';

/** The files to send. Both left out: the designer approves the reading as it is. */
export type Corrections = { rules?: string; components?: ComponentsFile };

export type Prepared =
  { corrections: Corrections; problems: [] } | { corrections: null; problems: string[] };

type Draft = { file: ComponentsFile; pieces: PieceDraft[]; originalRules: string; rules: string };

/** The files that differ from the reading, or what is wrong with them. */
export function prepareCorrections({ file, pieces, originalRules, rules }: Draft): Prepared {
  const corrections: Corrections = {};
  const problems: string[] = [];
  if (rules !== originalRules) {
    if (rules.trim() === '')
      problems.push('The rules text is empty. Write it again, or undo your changes.');
    corrections.rules = rules;
  }
  if (pieces.some(isChanged)) {
    const corrected = cleanComponentsFile(correctedFile(file, pieces));
    problems.push(...checkComponentsFile(corrected));
    corrections.components = corrected;
  }
  return problems.length > 0 ? { corrections: null, problems } : { corrections, problems: [] };
}

/** One line per change, for "Your changes". */
export function describeChanges({ file, pieces, originalRules, rules }: Draft): string[] {
  const changes = describePieceChanges(file, pieces);
  const lines = changedLineCount(originalRules, rules);
  if (rules !== originalRules) {
    changes.push(`Rules text: ${formatCountOf(lines, 'line')} changed`);
  }
  return changes;
}

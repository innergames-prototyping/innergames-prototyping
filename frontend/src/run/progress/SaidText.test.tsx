import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { AnalysisChapter } from './AnalysisChapter';
import { ReadingLine } from './ReadingLine';
import { sampleActivity, sampleEntry } from '../../screens/run/sampleActivity';

const SAID = 'Checks ` result() ` against `game_model.json`, then runs it.';
const AT = '2026-12-11T13:20:00Z';

function codeTexts(): (string | null)[] {
  return [...document.querySelectorAll('code')].map((code) => code.textContent);
}

describe('what the AI says in the Logbook', () => {
  it('shows inline code of the analysis without its backticks', () => {
    const line = { at: AT, actor: 'ai' as const, text: SAID };
    render(<AnalysisChapter title="Simulating" number={1} part={{ lines: [line] }} isCurrent />);

    expect(screen.getByText(/against/)).toHaveTextContent(
      'Checks result() against game_model.json, then runs it.',
    );
    expect(codeTexts()).toEqual(['result()', 'game_model.json']);
  });

  it('shows inline code of the reading without its backticks', () => {
    const entry = sampleEntry(2, { text: SAID });
    render(
      <ReadingLine line={{ type: 'entry', at: entry.at, entry }} activity={sampleActivity()} />,
    );

    expect(codeTexts()).toEqual(['result()', 'game_model.json']);
  });

  it('keeps the backticks of a command the tool ran', () => {
    const line = { at: AT, actor: 'tool' as const, text: 'Ran `ls`' };
    render(<AnalysisChapter title="Simulating" number={1} part={{ lines: [line] }} isCurrent />);

    expect(screen.getByText('Ran `ls`')).toBeInTheDocument();
  });
});

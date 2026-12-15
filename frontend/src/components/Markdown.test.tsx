import { render, screen, within } from '@testing-library/react';
import { expect, it } from 'vitest';
import { Markdown } from './Markdown';

const DOSSIER = `# Rules dossier

Each player gets **one** turn.

| Id | Question | Reading |
|----|----------|---------|
| I1 | Does the exit bonus count once? | Once per \\| game |
| I2 | Can a trap be moved? | No |

<script>alert(1)</script>

![a picture](https://example.com/picture.png)
`;

it('shows headings, text and tables of a run file', () => {
  render(<Markdown text={DOSSIER} />);

  expect(screen.getByRole('heading', { name: 'Rules dossier' })).toBeInTheDocument();
  expect(screen.getByText('one').tagName).toBe('STRONG');
  const table = screen.getByRole('table');
  expect(
    within(table)
      .getAllByRole('columnheader')
      .map((cell) => cell.textContent),
  ).toEqual(['Id', 'Question', 'Reading']);
  expect(within(table).getAllByRole('row')).toHaveLength(3);
  expect(within(table).getByText('Once per | game')).toBeInTheDocument();
});

it('shows no raw HTML and no outside images', () => {
  const { container } = render(<Markdown text={DOSSIER} />);

  expect(container.querySelector('script')).toBeNull();
  expect(container.querySelector('img')).toBeNull();
});

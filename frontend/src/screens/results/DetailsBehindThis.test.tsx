import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import type { Answer } from '../../test/mockApi';
import { mockApi } from '../../test/mockApi';
import { renderRoute } from '../../test/renderRoute';
import { RUN_ID, sampleHeadline, sampleRun } from '../../test/samples';

const RUN = `/api/v1/runs/${RUN_ID}`;
const LIMITATIONS = `${RUN}/files/analysis/out/D09_limitations.md`;
const DATA_NEEDED = `${RUN}/files/analysis/out/D11_data_needed.md`;

function showResults(files: Record<string, Answer>) {
  const requests = mockApi({
    [RUN]: sampleRun(),
    [`${RUN}/events?after=0`]: [],
    [`${RUN}/headline`]: sampleHeadline,
    ...files,
  });
  renderRoute(`/runs/${RUN_ID}/results`);
  return requests;
}

async function openDetails() {
  const summary = await screen.findByText('Details behind this');
  await userEvent.click(summary);
  const details = summary.closest('details');
  if (!details) throw new Error('"Details behind this" is not a disclosure');
  return within(details);
}

describe('details behind this', () => {
  it('loads nothing until the designer opens it', async () => {
    const requests = showResults({ [LIMITATIONS]: '# D09\n\n- One limit.' });

    expect(await screen.findByText('Details behind this')).toBeInTheDocument();
    expect(requests.map((request) => request.path)).not.toContain(LIMITATIONS);
  });

  it('shows the limitations and the data that would help when opened', async () => {
    showResults({
      [LIMITATIONS]: '# D09 Limitations\n\n- The players follow simple rules.',
      [DATA_NEEDED]:
        '# D11 Data needed\n\n| Category | Why |\n|---|---|\n| move | Most of the time |',
    });

    const details = await openDetails();

    expect(details.getByRole('heading', { name: 'Limitations' })).toBeInTheDocument();
    expect(await details.findByText('The players follow simple rules.')).toBeInTheDocument();
    expect(
      details.getByRole('heading', { name: 'Data that would make this sharper' }),
    ).toBeInTheDocument();
    expect(await details.findByRole('cell', { name: 'Most of the time' })).toBeInTheDocument();
    expect(details.queryByText('D09 Limitations')).not.toBeInTheDocument();
  });

  it('shows one file when the other is not there', async () => {
    showResults({ [LIMITATIONS]: '- The players follow simple rules.' });

    const details = await openDetails();

    expect(await details.findByText('The players follow simple rules.')).toBeInTheDocument();
    expect(await details.findByText('Not available for this run.')).toBeInTheDocument();
  });
});

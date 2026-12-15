import { screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { HeadlineResult } from '../../api/types';
import { apiError, mockApi } from '../../test/mockApi';
import { renderRoute } from '../../test/renderRoute';
import { RUN_ID, sampleHeadline, sampleRun } from '../../test/samples';

const RUN = `/api/v1/runs/${RUN_ID}`;
const LIMITATIONS = `${RUN}/files/analysis/out/D09_limitations.md`;

function headlineWith(change: (result: HeadlineResult['headline']) => void): HeadlineResult {
  const result = structuredClone(sampleHeadline);
  change(result.headline);
  return result;
}

function showTab(headline: HeadlineResult = sampleHeadline, limitations?: string | Response) {
  mockApi({
    [RUN]: sampleRun(),
    [`${RUN}/events?after=0`]: [],
    [`${RUN}/headline`]: headline,
    ...(limitations === undefined ? {} : { [LIMITATIONS]: limitations }),
  });
  renderRoute(`/runs/${RUN_ID}/results/assumptions?players=4`);
}

async function card(title: string) {
  const heading = await screen.findByRole('heading', { name: title });
  const section = heading.closest('section');
  if (section === null) throw new Error(`no card around ${title}`);
  return section;
}

async function restsOn(headline?: HeadlineResult) {
  showTab(headline);
  const list = within(await card('What this estimate rests on')).getByRole('list');
  return within(list)
    .getAllByRole('listitem')
    .map((item) => item.textContent);
}

describe('what this estimate rests on', () => {
  it('lists the players, the targets, the goal, the timing source and the games', async () => {
    expect(await restsOn()).toEqual([
      'Players: 2, 3 and 4',
      'Target per game: 30, 45 and 60 min',
      'Goal: within ±20% of the target',
      'Timing source: assumed, not measured',
      'Games simulated: 6,621',
      'Rules questions tested: 1',
    ]);
  });

  it('says what it does not know, never 0', async () => {
    const headline = headlineWith((data) => {
      data.targets.tolerance_pct = null;
      data.targets.min_by_player_count = { '2': 30, '4': 60 };
      data.games_executed = null;
      data.timings.categories_assumed = [];
    });

    expect(await restsOn(headline)).toEqual([
      'Players: 2, 3 and 4',
      'Target per game: 30 min at 2 players, not known at 3 players, 60 min at 4 players',
      'Goal: within the target; the tolerance is not known',
      'Timing source: not known',
      'Games simulated: not known',
      'Rules questions tested: 1',
    ]);
  });

  it('names where the timings came from when the designer gave some', async () => {
    const headline = headlineWith(({ timings }) => {
      timings.categories_provided = ['move', 'scoring'];
      timings.categories_inferred = ['round_end'];
      timings.categories_assumed = ['setup'];
      timings.scale_factors = { low: 0.9, typical: 1.1, high: 1.25 };
    });

    const lines = await restsOn(headline);
    expect(lines).toContain(
      'Timing source: your timings for 2 kinds of action, inferred for 1, assumed for 1',
    );
    expect(lines).toContain(
      'Assumed durations scaled to your timings: fast ×0.9, typical ×1.1, slow ×1.25',
    );
  });
});

describe('durations used', () => {
  it('shows each duration with where it came from', async () => {
    showTab();
    const table = within(await card('Durations used')).getByRole('table');
    const rows = within(table).getAllByRole('row');

    expect(rows.map((row) => row.textContent)).toEqual([
      'ActionFastTypicalSlowSource',
      'Set up5:008:0012:00Assumed',
      'Move0:100:200:40Assumed',
      'Move step0:100:200:40Assumed',
    ]);
  });

  it('marks provided and inferred durations, and an unknown duration as unknown', async () => {
    const changes = [
      { value_source: 'provided', low_s: null },
      { value_source: 'inferred' },
      { value_source: 'measured_twice' },
    ];
    const headline = headlineWith((data) => {
      data.duration_table = data.duration_table.map((row, index) => ({
        ...row,
        ...changes[index],
      }));
    });
    showTab(headline);
    const table = within(await card('Durations used')).getByRole('table');
    const rows = within(table).getAllByRole('row').slice(1);

    expect(rows.map((row) => row.textContent)).toEqual([
      'Set up–8:0012:00Provided',
      'Move0:100:200:40Inferred',
      'Move step0:100:200:40Not known',
    ]);
  });

  it('warns when every duration is assumed', async () => {
    showTab();

    expect(await screen.findByText('Every duration is assumed')).toBeInTheDocument();
  });

  it('does not warn when some durations were given', async () => {
    const headline = headlineWith(({ timings }) => {
      timings.assumed_share_of_play_time = 0.4;
    });
    showTab(headline);
    await card('Durations used');

    expect(screen.queryByText('Every duration is assumed')).not.toBeInTheDocument();
  });
});

describe('games you timed', () => {
  it('lists the timed games next to the simulated ones', async () => {
    const headline = headlineWith(({ timings }) => {
      timings.assumed_share_of_play_time = 0.5;
      timings.sessions = [
        { player_count: 3, observed_play_min: 41, simulated_median_play_min: 37.6, ratio: 1.09 },
        { player_count: 4, observed_play_min: null, simulated_median_play_min: 44, ratio: null },
      ];
    });
    showTab(headline);
    const rows = within(await card('Games you timed')).getAllByRole('row');

    expect(rows.map((row) => row.textContent)).toEqual([
      'PlayersYou timedSimulated middle',
      '3 players41 min38 min',
      '4 players–44 min',
    ]);
  });

  it('is left out when nobody timed the game', async () => {
    showTab();
    await card('Durations used');

    expect(screen.queryByRole('heading', { name: 'Games you timed' })).not.toBeInTheDocument();
  });
});

describe('how the rules were read', () => {
  it('lists each reading with how sure the analysis was', async () => {
    const headline = headlineWith((data) => {
      data.interpretations = [
        {
          id: 'I1',
          topic: 'Tile faces',
          reading: 'Mixed tiles',
          tag: 'G',
          tested_arm_ids: ['R-I1a'],
        },
        { id: 'I2', topic: 'Exit bonus', reading: 'Once per game', tag: 'L', tested_arm_ids: [] },
        {
          id: 'I3',
          topic: 'Turn order',
          reading: 'Clockwise',
          tag: 'C',
          tested_arm_ids: ['R-I3a'],
        },
        { id: 'I4', topic: 'Hand size', reading: 'Five cards', tag: 'L/G', tested_arm_ids: [] },
      ];
    });
    showTab(headline);
    const rows = within(await card('How the rules were read')).getAllByRole('row');

    expect(rows.map((row) => row.textContent)).toEqual([
      'Rules questionReading usedSource',
      'Tile facesMixed tilesAssumed',
      'Exit bonusOnce per gameInferred',
      'Turn orderClockwiseFrom the rules',
      'Hand sizeFive cardsNot known',
    ]);
    expect(await restsOn(headline)).toContain('Rules questions tested: 2');
  });

  it('says so when the analysis read no rule in its own way', async () => {
    showTab(headlineWith((data) => (data.interpretations = [])));

    expect(
      within(await card('How the rules were read')).getByText(
        'The analysis did not need to choose a reading of any rule.',
      ),
    ).toBeInTheDocument();
  });
});

describe('limitations', () => {
  it('shows the limitations of the run', async () => {
    showTab(sampleHeadline, '# D09 Limitations\n\n- Setting up is not part of the play time.\n');
    const limitations = await card('Limitations');

    expect(
      await within(limitations).findByText('Setting up is not part of the play time.'),
    ).toBeInTheDocument();
    expect(within(limitations).queryByText('D09 Limitations')).not.toBeInTheDocument();
  });

  it('says the limitations are not available when the run has none', async () => {
    showTab(sampleHeadline, apiError(404, 'no such file'));
    const limitations = await card('Limitations');

    expect(
      await within(limitations).findByText('The limitations of this run are not available.'),
    ).toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Durations used' })).toBeInTheDocument();
  });

  it('shows a failed load in the card only, with a way to try again', async () => {
    showTab(sampleHeadline, apiError(500, 'disk error'));
    const limitations = await card('Limitations');

    const alert = await within(limitations).findByRole('alert');
    expect(alert).toHaveTextContent('The limitations could not be loaded');
    expect(within(alert).getByRole('button', { name: 'Try again' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Durations used' })).toBeInTheDocument();
  });
});

import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { apiError, mockApi, mockUnreachableApi } from '../test/mockApi';
import { renderRoute } from '../test/renderRoute';
import { RUN_ID, sampleComponents, sampleHeadline, sampleRun } from '../test/samples';

const RUN = `/api/v1/runs/${RUN_ID}`;
const currentNavItem = () =>
  within(screen.getByRole('navigation', { name: 'InnerGames' })).getByRole('link', {
    current: 'page',
  });

function mockRun(changes: Parameters<typeof sampleRun>[0] = {}) {
  return mockApi({
    [RUN]: sampleRun(changes),
    [`${RUN}/events?after=0`]: [],
    [`${RUN}/components`]: sampleComponents,
    [`${RUN}/headline`]: sampleHeadline,
  });
}

describe('the shell', () => {
  it('opens on the onboarding, which leads to the saved games', async () => {
    mockApi({ '/api/v1/runs': [] });
    const { router } = renderRoute('/');

    expect(currentNavItem()).toHaveTextContent('Onboarding');
    await userEvent.click(screen.getByRole('link', { name: 'Get started' }));

    expect(router.state.location.pathname).toBe('/games');
    expect(currentNavItem()).toHaveTextContent('Saved games');
  });

  it('says so when InnerGames is not running', async () => {
    mockUnreachableApi();
    renderRoute('/games');

    expect(await screen.findByRole('alert')).toHaveTextContent('InnerGames is not running');
    expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument();
  });

  it('has a page for an address that is no screen', () => {
    renderRoute('/nothing-here');

    expect(screen.getByRole('heading', { name: 'This page is not here' })).toBeInTheDocument();
  });
});

describe('a run', () => {
  it('belongs to Import a game while it is busy, with the name of its game', async () => {
    mockRun({ state: 'running' });
    renderRoute(`/runs/${RUN_ID}`);

    expect(await screen.findByRole('heading', { name: 'Lethal Dungeon' })).toBeInTheDocument();
    expect(currentNavItem()).toHaveTextContent('Import a game');
  });

  it('says when there is no run at the address', async () => {
    mockApi({ [RUN]: apiError(404, `unknown run: ${RUN_ID}`) });
    renderRoute(`/runs/${RUN_ID}`);

    expect(await screen.findByRole('alert')).toHaveTextContent('This run is not here');
  });
});

describe('the results', () => {
  it('show the tabs and the side column for the largest player count', async () => {
    mockRun();
    renderRoute(`/runs/${RUN_ID}/results`);

    const tabs = await screen.findByRole('navigation', { name: 'Parts of the review' });
    expect(within(tabs).getByRole('link', { current: 'page' })).toHaveTextContent('Overview');
    expect(screen.getByRole('button', { name: '4', pressed: true })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'How long a game takes' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'What to try next' })).toBeInTheDocument();
    expect(currentNavItem()).toHaveTextContent('Saved games');
  });

  it('keep the chosen player count from tab to tab', async () => {
    mockRun();
    const { router } = renderRoute(`/runs/${RUN_ID}/results/overview`);

    await userEvent.click(await screen.findByRole('button', { name: '2' }));
    await userEvent.click(screen.getByRole('link', { name: 'Playtime' }));

    expect(router.state.location.pathname).toBe(`/runs/${RUN_ID}/results/playtime`);
    expect(screen.getByRole('button', { name: '2', pressed: true })).toBeInTheDocument();
  });

  it('are not ready while the run simulates', async () => {
    mockRun({ state: 'running', phase: 'analysis' });
    renderRoute(`/runs/${RUN_ID}/results`);

    expect(await screen.findByText('The review is not ready yet')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Follow the run' })).toBeInTheDocument();
  });

  it('say so when the result file cannot be used', async () => {
    mockApi({
      [RUN]: sampleRun(),
      [`${RUN}/events?after=0`]: [],
      [`${RUN}/headline`]: apiError(500, 'headline.json does not match Headline'),
    });
    renderRoute(`/runs/${RUN_ID}/results`);

    expect(await screen.findByRole('alert')).toHaveTextContent('This review could not be opened');
  });

  it('open the overview for a tab they do not have', async () => {
    mockRun();
    const { router } = renderRoute(`/runs/${RUN_ID}/results/charts`);

    await screen.findByRole('navigation', { name: 'Parts of the review' });
    expect(router.state.location.pathname).toBe(`/runs/${RUN_ID}/results/overview`);
  });
});

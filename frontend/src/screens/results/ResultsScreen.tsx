import type { ComponentType } from 'react';
import { Navigate, useParams, useSearchParams } from 'react-router';
import { getHeadline } from '../../api/runs';
import type { Headline } from '../../api/types';
import { useLoad } from '../../api/useLoad';
import { paths, type ResultsTab } from '../../app/paths';
import { ButtonLink } from '../../components/ButtonLink';
import { OptionSwitch } from '../../components/OptionSwitch';
import { PageHeader } from '../../components/PageHeader';
import { Tabs } from '../../components/Tabs';
import { useRunContext } from '../../run/RunContext';
import { AssumptionsCard } from './AssumptionsCard';
import { AssumptionsTab } from './AssumptionsTab';
import { DetailsBehindThis } from './DetailsBehindThis';
import { DetailsTab } from './DetailsTab';
import { HowSureIsThis } from './HowSureIsThis';
import { OutcomeTab } from './OutcomeTab';
import { OverviewTab } from './OverviewTab';
import { PlaytimeTab } from './PlaytimeTab';
import { ResultCards } from './ResultCards';
import { ResultsError } from './ResultsError';
import { ResultsLoading } from './ResultsLoading';
import { ResultsNotReady } from './ResultsNotReady';
import type { ResultsProps } from './resultsProps';
import { WhatToTryNext } from './WhatToTryNext';

const TABS: Record<ResultsTab, { label: string; Tab: ComponentType<ResultsProps> }> = {
  overview: { label: 'Overview', Tab: OverviewTab },
  playtime: { label: 'Playtime', Tab: PlaytimeTab },
  assumptions: { label: 'Assumptions', Tab: AssumptionsTab },
  details: { label: 'Details', Tab: DetailsTab },
  outcome: { label: 'Outcome', Tab: OutcomeTab },
};

const TAB_ORDER: ResultsTab[] = ['overview', 'playtime', 'assumptions', 'details', 'outcome'];

const isResultsTab = (tab: string): tab is ResultsTab => Object.hasOwn(TABS, tab);

async function loadHeadline(runId: string, signal: AbortSignal): Promise<Headline> {
  return (await getHeadline(runId, signal)).headline;
}

/**
 * The results of a run: the frame the result parts fill in. Each tab and each card is its own
 * file, so the issues that build them do not edit the same file.
 */
export function ResultsScreen() {
  const { run, title } = useRunContext();
  const { tab = 'overview' } = useParams();
  const headline = useLoad(loadHeadline, run.state === 'done' ? run.id : null);

  if (!isResultsTab(tab)) return <Navigate to={paths.results(run.id)} replace />;
  const subtitle = 'Does one game fit the target time for its player count?';
  if (run.state !== 'done' || headline.status !== 'ready') {
    return (
      <>
        <PageHeader title={title} subtitle={subtitle} />
        {run.state !== 'done' && <ResultsNotReady run={run} />}
        {run.state === 'done' && headline.status === 'loading' && <ResultsLoading />}
        {run.state === 'done' && headline.status === 'failed' && (
          <ResultsError run={run} error={headline.error} onRetry={headline.reload} />
        )}
      </>
    );
  }
  return <Results title={title} subtitle={subtitle} tab={tab} headline={headline.data} />;
}

type ResultsViewProps = { title: string; subtitle: string; tab: ResultsTab; headline: Headline };

function Results({ title, subtitle, tab, headline }: ResultsViewProps) {
  const { run } = useRunContext();
  const [search, setSearch] = useSearchParams();
  const counts = headline.player_counts;
  const asked = Number(search.get('players'));
  const playerCount = counts.includes(asked) ? asked : (counts.at(-1) ?? 0);
  const props: ResultsProps = { run, headline, playerCount };
  const { Tab } = TABS[tab];

  const playerSwitch = (
    <OptionSwitch
      label="Players"
      options={counts}
      current={playerCount}
      onSelect={(count) => {
        setSearch({ players: String(count) }, { replace: true });
      }}
    />
  );
  return (
    <>
      <PageHeader title={title} subtitle={subtitle} actions={playerSwitch} />
      <div className="cols">
        <div className="stack">
          <ResultCards {...props} />
          <Tabs label="Parts of the review" tabs={resultsTabs(run.id, tab, playerCount)} />
          <Tab {...props} />
        </div>
        <div className="stack">
          <SideColumn {...props} />
        </div>
      </div>
      <div className="foot-actions">
        <ButtonLink to={paths.savedGames}>Back to saved games</ButtonLink>
        <ButtonLink to={paths.importGame}>Import another game</ButtonLink>
      </div>
    </>
  );
}

/** The tabs keep the chosen player count. */
function resultsTabs(runId: string, current: ResultsTab, playerCount: number) {
  return TAB_ORDER.map((name) => ({
    label: TABS[name].label,
    to: paths.results(runId, name, playerCount),
    isCurrent: name === current,
  }));
}

/** The cards at the right of every tab. */
function SideColumn(props: ResultsProps) {
  return (
    <>
      <WhatToTryNext {...props} />
      <DetailsBehindThis {...props} />
      <HowSureIsThis {...props} />
      <AssumptionsCard {...props} />
    </>
  );
}

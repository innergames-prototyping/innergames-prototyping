import { Card } from '../../components/Card';
import { CaveatBox } from '../../components/CaveatBox';
import { assumptionFacts } from './assumptionFacts';
import { DurationsUsed } from './DurationsUsed';
import { Limitations } from './Limitations';
import type { ResultsProps } from './resultsProps';
import { RuleReadings } from './RuleReadings';
import { TimedGames } from './TimedGames';

/** The Assumptions tab: targets, durations and their sources, rule readings, limitations. Issue #16. */
export function AssumptionsTab({ run, headline }: ResultsProps) {
  const facts = assumptionFacts(headline);
  const hasTimedGames = facts.timedGames.length > 0;
  return (
    <>
      <Card title="What this estimate rests on">
        <ul className="dot-list">
          {facts.restsOn.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      </Card>
      <DurationsUsed durations={facts.durations} />
      {facts.isEveryDurationAssumed && (
        <CaveatBox title="Every duration is assumed">
          <p>{caveatText(hasTimedGames)}</p>
        </CaveatBox>
      )}
      {hasTimedGames && <TimedGames games={facts.timedGames} />}
      <RuleReadings readings={facts.readings} />
      <Limitations runId={run.id} />
    </>
  );
}

function caveatText(hasTimedGames: boolean): string {
  const figures = hasTimedGames
    ? 'The playtime figures move with these assumptions.'
    : 'No measured timings have been supplied yet, so the playtime figures move with these assumptions.';
  return `${figures} To add your own times, tick "Durations and rules questions" at the next import.`;
}

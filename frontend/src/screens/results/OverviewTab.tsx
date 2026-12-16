import { PlayTimeChart } from './PlayTimeChart';
import type { ResultsProps } from './resultsProps';

/** The Overview tab: the play-time chart. Issue #67. */
export function OverviewTab(props: ResultsProps) {
  return <PlayTimeChart {...props} />;
}

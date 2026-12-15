import { Navigate, useParams } from 'react-router';
import { getFileText, getMissingNumbers, RUN_FILES } from '../../api/runs';
import { useLoad } from '../../api/useLoad';
import { pathForRun, paths, type CheckpointBView } from '../../app/paths';
import { PageHeader } from '../../components/PageHeader';
import { Tabs, type Tab } from '../../components/Tabs';
import { useRunContext } from '../../run/RunContext';
import './checkpoint-b.css';
import { groupDurations } from './durations';
import { DurationsView } from './DurationsView';
import { readInterpretations } from './interpretations';
import { RulesView } from './RulesView';
import { summarize } from './steering';
import { SideColumn } from './SideColumn';
import { useSteering } from './useSteering';

const loadDossier = (runId: string, signal: AbortSignal) =>
  getFileText(runId, RUN_FILES.rulesDossier, signal);

/** Checkpoint B: the durations and the rules dossier before the simulation. Issue #11. */
export function CheckpointBScreen() {
  const { run } = useRunContext();
  const { view } = useParams();
  if (run.state !== 'waiting' || run.checkpoint !== 'B') {
    return <Navigate to={pathForRun(run)} replace />;
  }
  return <CheckpointB view={view === 'rules' ? 'rules' : 'durations'} />;
}

function CheckpointB({ view }: { view: CheckpointBView }) {
  const { run, title } = useRunContext();
  const durations = useLoad(getMissingNumbers, run.id);
  const dossier = useLoad(loadDossier, run.id);
  const groups = durations.status === 'ready' ? groupDurations(durations.data.rows) : [];
  const interpretations =
    dossier.status === 'ready' ? { ...dossier, data: readInterpretations(dossier.data) } : dossier;
  const form = useSteering(view, groups);
  return (
    <div className="checkpoint-b">
      <PageHeader
        title="Check durations and rules questions"
        subtitle={`${title}. Your durations and answers go into the simulation; the games you timed are compared with it. Nothing runs until you continue.`}
      />
      <div className="cols">
        <div className="stack">
          <Tabs label="Checkpoint B" tabs={viewTabs(run.id, view)} />
          {view === 'rules' ? (
            <RulesView dossier={dossier} />
          ) : (
            <DurationsView
              durations={durations}
              groups={groups}
              interpretations={interpretations}
              form={form}
            />
          )}
        </div>
        <SideColumn
          form={form}
          lines={summarize(form.draft, groups)}
          durations={durations.status === 'ready' ? durations.data : undefined}
        />
      </div>
    </div>
  );
}

function viewTabs(runId: string, view: CheckpointBView): Tab[] {
  return [
    { label: 'Durations and questions', view: 'durations' as const },
    { label: 'How the rules were read', view: 'rules' as const },
  ].map((tab) => ({
    label: tab.label,
    to: paths.checkpointB(runId, tab.view),
    isCurrent: tab.view === view,
  }));
}

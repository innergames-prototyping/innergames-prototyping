import { useNavigate } from 'react-router';
import type { ActivityFeed, ComponentsFile } from '../../api/types';
import { paths, type CheckpointAView } from '../../app/paths';
import { CaveatBox } from '../../components/CaveatBox';
import { StopRunButton } from '../../components/StopRunButton';
import { Tabs } from '../../components/Tabs';
import { useRunContext } from '../../run/RunContext';
import { ChangesCard } from './ChangesCard';
import { describeChanges } from './corrections';
import { LookFirstCard } from './LookFirstCard';
import { PiecesView } from './PiecesView';
import { doubtsOf, rulebookPages } from './readingLinks';
import { RulebookCard } from './RulebookCard';
import { RulesTextEditor } from './RulesTextEditor';
import { useCheckpointDraft, type CheckpointDraft } from './useCheckpointDraft';
import { STILL_EDITING, useContinue } from './useContinue';

type CheckpointAReviewProps = {
  view: CheckpointAView;
  file: ComponentsFile;
  originalRules: string;
  /** Pictures and doubts of the reading; null when the activity could not be read. */
  feed: ActivityFeed | null;
};

/** The two views of checkpoint A and the corrections, which stay when the view changes. */
export function CheckpointAReview({ view, file, originalRules, feed }: CheckpointAReviewProps) {
  const { run } = useRunContext();
  const draft = useCheckpointDraft(file, originalRules);
  const entries = draft.pieces.filter((piece) => piece.current !== null).length;
  const tabs = [
    { label: `Pieces · ${String(entries)} entries`, view: 'pieces' as const },
    { label: 'Rules text', view: 'rules' as const },
  ].map((tab) => ({
    label: tab.label,
    to: paths.checkpointA(run.id, tab.view),
    isCurrent: tab.view === view,
  }));
  return (
    <div className="cols checkpoint-a">
      <div className="stack">
        <Tabs label="What to check" tabs={tabs} />
        {view === 'pieces' ? (
          <PiecesView file={file} feed={feed} draft={draft} />
        ) : (
          <RulesTextEditor originalRules={originalRules} draft={draft} />
        )}
      </div>
      <SideColumn {...{ view, file, originalRules, feed, draft }} />
    </div>
  );
}

/** What to look at first, the changes with "Continue", and "Stop the run". */
function SideColumn(props: CheckpointAReviewProps & { draft: CheckpointDraft }) {
  const { view, file, originalRules, feed, draft } = props;
  const { run, reload } = useRunContext();
  const navigate = useNavigate();
  const sending = useContinue(file, originalRules, draft);
  const { preview } = draft;
  const changes = describeChanges({
    file,
    pieces: preview.pieces,
    originalRules,
    rules: draft.rules,
  });
  // After a blocked "Continue" the problems say it already, with what to do.
  if (preview.hasWrongInput && !sending.problems.includes(STILL_EDITING)) {
    changes.push('A piece you are editing has a wrong value');
  }
  const doubts = feed ? doubtsOf(feed) : [];
  const pages = feed ? rulebookPages(feed) : [];
  const onStopped = () => {
    reload();
    void navigate(paths.run(run.id));
  };
  return (
    <div className="stack">
      {view === 'pieces' && doubts.length > 0 && <LookFirstCard doubts={doubts} />}
      {view === 'rules' && pages.length > 0 && <RulebookCard pages={pages} />}
      <ChangesCard changes={changes} sending={sending} onUndo={draft.undo} />
      {view === 'pieces' && (
        <CaveatBox title="Spelling stays as printed">
          <p>Keep names as the files print them, typos included, so they match the rules text.</p>
        </CaveatBox>
      )}
      <StopRunButton
        run={run}
        readersCost={feed?.cost.readers_usd ?? run.reads_cost_usd}
        onStopped={onStopped}
      />
    </div>
  );
}

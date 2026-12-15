import { useState } from 'react';
import type { Checkpoint } from '../../api/types';
import { paths } from '../../app/paths';
import { Button } from '../../components/Button';
import { ButtonLink } from '../../components/ButtonLink';
import { Card } from '../../components/Card';
import { FileRow } from '../../components/FileRow';
import { PageHeader } from '../../components/PageHeader';
import { Steps, type StepItem } from '../../components/Steps';
import { ACCEPTED_LONG } from './acceptedFiles';
import { CheckpointChoice } from './CheckpointChoice';
import { Dropzone } from './Dropzone';
import { RefusedFiles } from './RefusedFiles';
import { StartFailed } from './StartFailed';
import { useAddedFiles, type AddedFile, type AddedFiles } from './useAddedFiles';
import { useStartRun } from './useStartRun';
import './import.css';

const STEPS: StepItem[] = [
  { label: 'Add the game files', state: 'current' },
  { label: 'Prepare the run' },
  { label: 'Read the review' },
];

/** Import a game: add files and folders, choose the checkpoints, start a run. Issues #3, #139. */
export function ImportScreen() {
  const added = useAddedFiles();
  const run = useStartRun();
  const [verify, setVerify] = useState<Checkpoint[]>(['A', 'B']);
  const files = added.files;
  const canStart = isComplete(added) && !run.isStarting && !run.isBlocked;

  return (
    <>
      <PageHeader title="Import a game" subtitle="Add the game files, then start the review." />
      <div className="cols">
        <div className="stack">
          <RefusedFiles files={files} />
          {run.failure === undefined ? null : <StartFailed failure={run.failure} />}
          <Dropzone onAdd={(gathered) => void added.add(gathered).then(run.clear)} />
          <FilesAdded
            files={files}
            onRemove={(id) => {
              added.remove(id);
              run.clear();
            }}
          />
          <CheckpointChoice verify={verify} onChange={setVerify} />
          <StartRow
            canStart={canStart}
            isStarting={run.isStarting}
            onStart={() =>
              void run.start(
                files.map((each) => each.file),
                verify,
              )
            }
          />
        </div>
        <ImportAside />
      </div>
    </>
  );
}

/** There are files, all of them can be used, and none is still being checked. */
function isComplete({ files, isAdding }: AddedFiles): boolean {
  return files.length > 0 && files.every((file) => file.problem === undefined) && !isAdding;
}

type StartRowProps = { canStart: boolean; isStarting: boolean; onStart: () => void };

function StartRow({ canStart, isStarting, onStart }: StartRowProps) {
  return (
    <div className="row mt-4">
      <Button variant="primary" disabled={!canStart} onClick={onStart}>
        {isStarting ? 'Starting the review…' : 'Start the review'}
      </Button>
      <ButtonLink to={paths.savedGames}>Back to saved games</ButtonLink>
    </div>
  );
}

function FilesAdded({ files, onRemove }: { files: AddedFile[]; onRemove: (id: number) => void }) {
  if (files.length === 0) return null;
  return (
    <Card title="Files added">
      <div>
        {files.map(({ id, file, problem }) => (
          <FileRow
            key={id}
            name={file.name}
            size={file.size}
            problem={problem}
            onRemove={() => {
              onRemove(id);
            }}
          />
        ))}
      </div>
    </Card>
  );
}

function ImportAside() {
  return (
    <div className="stack">
      <Card title="What happens next">
        <Steps steps={STEPS} />
      </Card>
      <Card title="Accepted file types">
        <p className="muted">{ACCEPTED_LONG}</p>
      </Card>
    </div>
  );
}

import { Card } from '../../components/Card';
import { Chip } from '../../components/Chip';
import { ErrorState } from '../../components/ErrorState';
import { classNames } from '../../components/classNames';
import type { Reloadable } from './DurationsView';
import type { Interpretation } from './interpretations';
import { describeLoadError } from './loadWords';

type OpenPointsCardProps = {
  /** Read from the rules dossier. */
  interpretations: Reloadable<Interpretation[]>;
  answers: Record<string, string>;
  onAnswer: (id: string, answer: string) => void;
};

/** The points where the rules leave a choice, each with the reading used and room for an answer. */
export function OpenPointsCard({ interpretations, answers, onAnswer }: OpenPointsCardProps) {
  return (
    <Card title="What the rules leave open">
      <p className="small muted">
        The analysis chose a reading for each. Answer the ones you know.
      </p>
      <div className="stack mt-4">
        {interpretations.status === 'failed' && (
          <ErrorState
            words={describeLoadError(interpretations.error, 'The rules dossier')}
            onRetry={interpretations.reload}
          />
        )}
        {interpretations.status === 'ready' && interpretations.data.length === 0 && (
          <p>
            No points where the analysis chose a reading were found. Read the dossier under
            &ldquo;How the rules were read&rdquo;, and write what it should know in the note below.
          </p>
        )}
        {interpretations.status === 'ready' &&
          interpretations.data.map((interpretation) => (
            <OpenPoint
              key={interpretation.id}
              interpretation={interpretation}
              answer={answers[interpretation.id] ?? ''}
              onAnswer={(answer) => onAnswer(interpretation.id, answer)}
            />
          ))}
      </div>
    </Card>
  );
}

type OpenPointProps = {
  interpretation: Interpretation;
  answer: string;
  onAnswer: (answer: string) => void;
};

function OpenPoint({ interpretation: { id, text, reading }, answer, onAnswer }: OpenPointProps) {
  return (
    <div>
      <p>
        <Chip variant="plain">{id}</Chip> <span className="strong">{text}</span>
      </p>
      {reading !== undefined && <p className="small muted mt-1">Read as: {reading}</p>}
      <textarea
        className={classNames('textarea textarea-short mt-2', answer.trim() !== '' && 'is-changed')}
        aria-label={`Your answer to ${id}`}
        placeholder="Your answer"
        value={answer}
        onChange={(event) => onAnswer(event.target.value)}
      />
    </div>
  );
}

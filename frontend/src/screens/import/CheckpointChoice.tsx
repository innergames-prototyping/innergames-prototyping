import type { Checkpoint } from '../../api/types';
import { Card } from '../../components/Card';
import { classNames } from '../../components/classNames';

const CHOICES: { checkpoint: Checkpoint; title: string; when: string }[] = [
  {
    checkpoint: 'A',
    title: 'The pieces and rules text',
    when: 'After the files are read, before the simulation.',
  },
  {
    checkpoint: 'B',
    title: 'Durations and rules questions',
    when: 'Before thousands of games are simulated. You can add your own timings.',
  },
];

type CheckpointChoiceProps = {
  verify: Checkpoint[];
  onChange: (verify: Checkpoint[]) => void;
};

/** Where the run stops for the designer: checkpoints A and B, sent as `verify`. */
export function CheckpointChoice({ verify, onChange }: CheckpointChoiceProps) {
  return (
    <Card title="Stop for me to check">
      <div className="list">
        {CHOICES.map(({ checkpoint, title, when }) => {
          const isOn = verify.includes(checkpoint);
          return (
            <label key={checkpoint} className={classNames('check', isOn && 'is-on')}>
              <input
                type="checkbox"
                className="visually-hidden"
                checked={isOn}
                onChange={() => {
                  const others = verify.filter((other) => other !== checkpoint);
                  const next = isOn ? others : [...others, checkpoint];
                  onChange(CHOICES.map((c) => c.checkpoint).filter((c) => next.includes(c)));
                }}
              />
              <span className="check-box" aria-hidden="true" />
              <span>
                <span className="strong">{title}</span>
                <br />
                <span className="small muted">{when}</span>
              </span>
            </label>
          );
        })}
      </div>
    </Card>
  );
}

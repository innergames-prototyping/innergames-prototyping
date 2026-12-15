import type { MissingNumbersResult } from '../../api/types';
import type { Loaded } from '../../api/useLoad';
import { NoteCard } from './NoteCard';
import type { DurationGroup } from './durations';
import { DurationsCard } from './DurationsCard';
import type { Interpretation } from './interpretations';
import { OpenPointsCard } from './OpenPointsCard';
import { TimedGamesCard } from './TimedGamesCard';
import type { SteeringForm } from './useSteering';

export type Reloadable<T> = Loaded<T> & { reload: () => void };

type DurationsViewProps = {
  durations: Reloadable<MissingNumbersResult>;
  groups: DurationGroup[];
  interpretations: Reloadable<Interpretation[]>;
  form: SteeringForm;
};

/** The durations, the games the designer timed, the open rules points and a note. */
export function DurationsView({ durations, groups, interpretations, form }: DurationsViewProps) {
  const { draft, setDraft, errors } = form;
  return (
    <>
      <DurationsCard
        durations={durations}
        groups={groups}
        times={draft.times}
        errors={errors}
        onChange={(category, times) =>
          setDraft((before) => ({ ...before, times: { ...before.times, [category]: times } }))
        }
      />
      <TimedGamesCard
        games={draft.games}
        errors={errors}
        onChange={(games) => setDraft((before) => ({ ...before, games }))}
      />
      <OpenPointsCard
        interpretations={interpretations}
        answers={draft.answers}
        onAnswer={(id, answer) =>
          setDraft((before) => ({ ...before, answers: { ...before.answers, [id]: answer } }))
        }
      />
      <NoteCard
        note={draft.note}
        onChange={(note) => setDraft((before) => ({ ...before, note }))}
      />
    </>
  );
}

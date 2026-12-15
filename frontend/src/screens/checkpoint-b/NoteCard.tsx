import { Card } from '../../components/Card';
import { classNames } from '../../components/classNames';

type NoteCardProps = { note: string; onChange: (note: string) => void };

/** A note in the designer's own words for the analysis. */
export function NoteCard({ note, onChange }: NoteCardProps) {
  return (
    <Card>
      <label className="label" htmlFor="checkpoint-b-note">
        Anything else the analysis should know
      </label>
      <textarea
        id="checkpoint-b-note"
        className={classNames('textarea', note.trim() !== '' && 'is-changed')}
        placeholder="A note in your own words"
        value={note}
        onChange={(event) => onChange(event.target.value)}
      />
    </Card>
  );
}

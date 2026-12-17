import { Button } from '../../components/Button';
import { Card } from '../../components/Card';
import { Table } from '../../components/Table';
import { DraftInput } from './DraftInput';
import { FieldErrorWords } from './FieldErrorWords';
import { FirstPlayCheck } from './FirstPlayCheck';
import { emptyGame, errorElementId, fieldKey, type FieldErrors, type GameDraft } from './steering';

type TimedGamesCardProps = {
  games: GameDraft[];
  errors: FieldErrors;
  onChange: (games: GameDraft[]) => void;
};

const COLUMNS = [
  { label: 'Players' },
  { label: 'Play, minutes' },
  { label: 'Setup, minutes' },
  { label: 'First game for them' },
  { label: <span className="visually-hidden">Remove</span> },
];

/** The field of `GameDraft` behind each column. */
const DRAFT_FIELDS = { players: 'players', play: 'playMinutes', setup: 'setupMinutes' } as const;

/** Real games the designer timed, which the review compares with the simulation. */
export function TimedGamesCard({ games, errors, onChange }: TimedGamesCardProps) {
  const change = (index: number, game: GameDraft) =>
    onChange(games.map((other, at) => (at === index ? game : other)));
  return (
    <Card title="Games you timed">
      <p className="small muted">A real game from first turn to final scoring.</p>
      {games.length > 0 && (
        <div className="mt-4">
          <Table columns={COLUMNS}>
            {games.map((game, index) => (
              <TimedGameRow
                key={index}
                number={index + 1}
                game={game}
                errors={errors}
                onChange={(changed) => change(index, changed)}
                onRemove={() => onChange(games.filter((_, at) => at !== index))}
              />
            ))}
          </Table>
        </div>
      )}
      <Button isSmall className="mt-3" onClick={() => onChange([...games, emptyGame()])}>
        Add a timed game
      </Button>
    </Card>
  );
}

type TimedGameRowProps = {
  /** The game's place in the list, from 1. */
  number: number;
  game: GameDraft;
  errors: FieldErrors;
  onChange: (game: GameDraft) => void;
  onRemove: () => void;
};

function TimedGameRow({ number, game, errors, onChange, onRemove }: TimedGameRowProps) {
  const field = (name: keyof typeof DRAFT_FIELDS, label: string) => (
    <GameFieldCell
      label={`${label}, game ${String(number)}`}
      value={game[DRAFT_FIELDS[name]]}
      errorKey={fieldKey(name, number - 1)}
      errors={errors}
      onChange={(text) => onChange({ ...game, [DRAFT_FIELDS[name]]: text })}
    />
  );
  return (
    <tr>
      {field('players', 'Players')}
      {field('play', 'Play, minutes')}
      {field('setup', 'Setup, minutes')}
      <td>
        <FirstPlayCheck
          label={`First game for them, game ${String(number)}`}
          isOn={game.isFirstPlay}
          onChange={() => onChange({ ...game, isFirstPlay: !game.isFirstPlay })}
        />
      </td>
      <td>
        <Button
          isSmall
          variant="quiet"
          onClick={onRemove}
          aria-label={`Remove game ${String(number)}`}
        >
          Remove
        </Button>
      </td>
    </tr>
  );
}

type GameFieldCellProps = {
  label: string;
  value: string;
  errorKey: string;
  errors: FieldErrors;
  onChange: (value: string) => void;
};

function GameFieldCell({ label, value, errorKey, errors, onChange }: GameFieldCellProps) {
  return (
    <td>
      <DraftInput
        label={label}
        value={value}
        errorId={errors[errorKey] === undefined ? undefined : errorElementId(errorKey)}
        onChange={onChange}
      />
      <FieldErrorWords errors={errors} keys={[errorKey]} />
    </td>
  );
}

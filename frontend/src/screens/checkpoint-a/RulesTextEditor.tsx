import { Card } from '../../components/Card';
import { formatCount } from '../../format/format';
import type { CheckpointDraft } from './useCheckpointDraft';

type RulesTextEditorProps = { originalRules: string; draft: CheckpointDraft };

/** The rules text the reading wrote, to correct as plain text. */
export function RulesTextEditor({ originalRules, draft }: RulesTextEditorProps) {
  const isEdited = draft.rules !== originalRules;
  const length = `${formatCount(draft.rules.length)} characters${isEdited ? ' · edited' : ''}`;
  return (
    <Card title="Rules text" aside={<span className="small muted">{length}</span>}>
      <textarea
        className="textarea textarea-tall"
        aria-label="Rules text"
        spellCheck={false}
        value={draft.rules}
        onChange={(event) => draft.changeRules(event.target.value)}
      />
      <p className="help">
        Written as it is printed, page by page. Card and tile text is in the pieces, not here.
      </p>
    </Card>
  );
}

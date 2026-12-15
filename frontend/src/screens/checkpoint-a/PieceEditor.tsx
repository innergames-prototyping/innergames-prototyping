import type { KeyboardEvent } from 'react';
import { Button } from '../../components/Button';
import { fieldLabel, type ComponentKind, type KindField } from './fieldWords';
import type { Editing } from './draftState';
import type { PieceForm } from './pieceForm';
import { Thumb } from './Thumb';

type PieceEditorProps = {
  editing: Editing;
  kind: ComponentKind;
  image: string | null;
  actions: { change: (form: PieceForm) => void; done: () => void; remove: () => void };
};

/** The row of the piece being edited: an input per value, and what is wrong after "Done". */
export function PieceEditor({ editing, kind, image, actions }: PieceEditorProps) {
  const { form, problems } = editing;
  const fields = kind.fields ?? [];
  const setValue = (name: string, value: string) => {
    actions.change({ ...form, values: { ...form.values, [name]: value } });
  };
  return (
    <>
      <tr onKeyDown={doneOnEnter(actions.done)}>
        <td>
          <Thumb image={image} />
        </td>
        <td>
          <PlainInput
            label="Name"
            value={form.title}
            onChange={(title) => actions.change({ ...form, title })}
          />
        </td>
        {fields.map((field) => (
          <td key={field.name}>
            <FieldInput field={field} value={form.values[field.name] ?? ''} onChange={setValue} />
          </td>
        ))}
        <td className="num">
          <PlainInput
            label="Count"
            isNumber
            value={form.count}
            onChange={(count) => actions.change({ ...form, count })}
          />
        </td>
        <td>
          <EditorButtons actions={actions} />
        </td>
      </tr>
      {problems.length > 0 && <ProblemsRow problems={problems} columns={fields.length + 3} />}
    </>
  );
}

function doneOnEnter(done: () => void) {
  return (event: KeyboardEvent) => {
    if (event.key === 'Enter') done();
  };
}

/** What is wrong with the inputs, under them. */
function ProblemsRow({ problems, columns }: { problems: string[]; columns: number }) {
  return (
    <tr>
      <td />
      <td colSpan={columns}>
        <ul className="problems small alert-text" role="alert">
          {problems.map((problem) => (
            <li key={problem}>{problem}</li>
          ))}
        </ul>
      </td>
    </tr>
  );
}

type FieldInputProps = {
  field: KindField;
  value: string;
  onChange: (name: string, value: string) => void;
};

/** A choice for an enum, else a text input. A list is typed with commas. */
function FieldInput({ field, value, onChange }: FieldInputProps) {
  const label = fieldLabel(field.name);
  if (field.type === 'enum') {
    const choices = field.enum_values ?? [];
    return (
      <select
        className="input input-small"
        aria-label={label}
        value={value}
        onChange={(event) => onChange(field.name, event.target.value)}
      >
        <option value="">Not printed</option>
        {(choices.includes(value) || value === '' ? choices : [value, ...choices]).map((choice) => (
          <option key={choice} value={choice}>
            {choice}
          </option>
        ))}
      </select>
    );
  }
  return (
    <PlainInput
      label={label}
      hint={field.type === 'list' ? 'Separate the items with commas' : field.description}
      isNumber={field.type === 'integer'}
      value={value}
      onChange={(typed) => onChange(field.name, typed)}
    />
  );
}

type PlainInputProps = {
  label: string;
  hint?: string;
  isNumber?: boolean;
  value: string;
  onChange: (value: string) => void;
};

function PlainInput({ label, hint, isNumber, value, onChange }: PlainInputProps) {
  return (
    <input
      className={isNumber ? 'input input-small input-num' : 'input input-small'}
      aria-label={label}
      title={hint}
      inputMode={isNumber ? 'numeric' : undefined}
      value={value}
      onChange={(event) => onChange(event.target.value)}
    />
  );
}

function EditorButtons({ actions }: { actions: PieceEditorProps['actions'] }) {
  return (
    <div className="row nowrap gap-2">
      <Button isSmall onClick={actions.done}>
        Done
      </Button>
      <Button isSmall variant="quiet" onClick={actions.remove}>
        Remove
      </Button>
    </div>
  );
}

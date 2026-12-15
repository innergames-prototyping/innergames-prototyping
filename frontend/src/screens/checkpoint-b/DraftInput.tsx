import { classNames } from '../../components/classNames';

type DraftInputProps = {
  /** The name a screen reader gives the field. */
  label: string;
  value: string;
  onChange: (value: string) => void;
  /** The id of the words for what is wrong with it; set only while it is wrong. */
  errorId?: string;
  placeholder?: string;
};

/** A small number field of the checkpoint form. A field the designer filled in is cream. */
export function DraftInput({ label, value, onChange, errorId, placeholder }: DraftInputProps) {
  return (
    <input
      type="text"
      className={classNames('input input-small input-num', value.trim() !== '' && 'is-changed')}
      aria-label={label}
      aria-invalid={errorId === undefined ? undefined : true}
      aria-describedby={errorId}
      autoComplete="off"
      placeholder={placeholder}
      value={value}
      onChange={(event) => onChange(event.target.value)}
    />
  );
}

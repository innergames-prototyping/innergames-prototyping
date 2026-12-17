import { classNames } from '../../components/classNames';

type FirstPlayCheckProps = { label: string; isOn: boolean; onChange: () => void };

/** "Yes" when the game was the first for its players. The box shows the hidden input's state. */
export function FirstPlayCheck({ label, isOn, onChange }: FirstPlayCheckProps) {
  return (
    <label className={classNames('check', isOn && 'is-on')}>
      <input
        type="checkbox"
        className="visually-hidden"
        aria-label={label}
        checked={isOn}
        onChange={onChange}
      />
      <span className="check-box" aria-hidden="true" />
      <span aria-hidden="true">Yes</span>
    </label>
  );
}

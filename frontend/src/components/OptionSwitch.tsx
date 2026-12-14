type OptionSwitchProps<Value extends string | number> = {
  label: string;
  options: Value[];
  current: Value;
  onSelect: (value: Value) => void;
  /** How an option reads, when not as itself: `(speed) => \`${speed}×\``. */
  format?: (value: Value) => string;
};

/** A row of small buttons of which one is on, such as Players 2 3 4. */
export function OptionSwitch<Value extends string | number>({
  label,
  options,
  current,
  onSelect,
  format = String,
}: OptionSwitchProps<Value>) {
  return (
    <div className="switch" role="group" aria-label={label}>
      <span className="switch-label" aria-hidden="true">
        {label}
      </span>
      {options.map((option) => (
        <button
          key={option}
          type="button"
          className={option === current ? 'switch-option is-current' : 'switch-option'}
          aria-pressed={option === current}
          onClick={() => {
            onSelect(option);
          }}
        >
          {format(option)}
        </button>
      ))}
    </div>
  );
}

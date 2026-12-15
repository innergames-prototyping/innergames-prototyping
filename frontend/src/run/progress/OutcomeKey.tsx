/** What the borders of the pieces in the grid of reads mean. */
export function OutcomeKey() {
  return (
    <div className="key">
      <span>
        <i />
        Readers agree
      </span>
      <span>
        <i className="is-second" />
        Read again
      </span>
      <span>
        <i className="is-flagged" />
        Readers disagree
      </span>
      <span>
        <i className="is-waiting" />
        Not read yet
      </span>
    </div>
  );
}

import styles from "./MetricSlot.module.css";

/*
  One of the three big numbers at the top of the results screen, from the
  Figma component "V5 / Metric slot" (node 451:221).

  The Figma note on the component says the label, the value and the source
  line are separate layers so one slot can carry any output field. That is
  exactly how it is built here: the slot knows nothing about playtime or
  verdicts, it takes three strings.

  The Figma layer names are worth keeping, because they say which backend
  field each slot is meant to carry:

    Slot / playtime.play_min.typical.median   Typical playtime
    Slot / playtime.p_play_within_target      Inside one lesson
    Slot / playtime.verdict                   Verdict

  The middle one matters. There is no p_play_within_target field in the
  backend. There is p_play_exceeds_target, and "within target" is its
  opposite, which is what lib/api/select.ts computes. The designer's own
  naming is the best evidence we have that this is the right field.

  The value is a string, not a number, because by the time it reaches here it
  has already been through lib/format.ts and may well be "XX min".
*/

interface MetricSlotProps {
  label: string;
  value: string;
  source: string;
  /*
    Whether the slot draws its own box.

    On the results screen the three slots sit straight on the page, so each
    one has a border of its own, node 451:221. In the saved games side panel
    they sit inside a card that already has one, node 452:306, so they drop
    theirs rather than drawing a box inside a box. Same component, because
    nothing else about them changes.
  */
  framed?: boolean;
}

export function MetricSlot({
  label,
  value,
  source,
  framed = true,
}: MetricSlotProps) {
  return (
    <div className={framed ? styles.slot : `${styles.slot} ${styles.bare}`}>
      {/*
        The little upright bar on the left edge. It carries no information
        that the text does not, so it is hidden from screen readers rather
        than being read out as a stray graphic.
      */}
      <span className={styles.accent} aria-hidden="true" />
      <p className={styles.label}>{label}</p>
      <p className={styles.value}>{value}</p>
      <p className={styles.source}>{source}</p>
    </div>
  );
}

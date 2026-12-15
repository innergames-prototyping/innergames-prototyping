import { CaveatBox } from '../../components/CaveatBox';

/** Where the time left comes from. */
export function HowSure({ basis }: { basis: string }) {
  return (
    <CaveatBox title="How sure is this">
      <p>{basis}</p>
    </CaveatBox>
  );
}

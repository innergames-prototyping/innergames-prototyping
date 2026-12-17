import { ButtonLink } from '../components/ButtonLink';
import { CaveatBox } from '../components/CaveatBox';
import { PageHeader } from '../components/PageHeader';

/** An address that is no screen. */
export function NotFoundScreen() {
  return (
    <>
      <PageHeader title="This page is not here" />
      <CaveatBox
        title="InnerGames has no page at this address"
        actions={
          <ButtonLink to="/games" variant="primary">
            Open your saved games
          </ButtonLink>
        }
      >
        <p>Open a game from your saved games.</p>
      </CaveatBox>
    </>
  );
}

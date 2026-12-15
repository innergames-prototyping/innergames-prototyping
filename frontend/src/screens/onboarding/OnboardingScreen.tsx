import { paths } from '../../app/paths';
import { ButtonLink } from '../../components/ButtonLink';
import { CaveatBox } from '../../components/CaveatBox';

/** The first screen: what the tool does, and the way to the saved games. */
export function OnboardingScreen() {
  return (
    <div className="centered">
      <section className="card intro" aria-labelledby="onboarding-title">
        <p className="eyebrow">Before the next playtest</p>
        <h1 id="onboarding-title" className="intro-title">
          See how long a game takes before you test it again
        </h1>
        <p className="lead mt-4">
          This tool estimates how long one session of a board game lasts and how often it finishes
          inside one lesson, so you can check a change to the game before you run more playtests
          with a class.
        </p>
        <CaveatBox title="Saved games" className="mt-4">
          <p>
            The list of games you have already prepared here. Each one opens its playtime review.
            Importing a game is optional, you can look around first.
          </p>
        </CaveatBox>
        <div className="row mt-4">
          <ButtonLink to={paths.savedGames} variant="primary">
            Get started
          </ButtonLink>
          <ButtonLink to={paths.importGame}>Import a game</ButtonLink>
          <ButtonLink to={paths.savedGames} variant="quiet">
            Skip
          </ButtonLink>
        </div>
        <p className="small muted mt-6">
          Get started opens your saved games. Skip goes straight there without the tour.
        </p>
      </section>
    </div>
  );
}

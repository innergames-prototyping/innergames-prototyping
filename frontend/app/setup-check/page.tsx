import styles from "./page.module.css";
import { getHeadline, listSavedGames } from "@/lib/api";
import { formatCount, formatMinutes, formatShare } from "@/lib/format";

/*
  A setup check page. It is not one of the six Version 5 screens.
  Its only job is to prove the chain works end to end: the dev server runs,
  the design tokens load, Manrope loads, and the mock service boundary
  returns data that the formatters turn into the wireframe placeholders.
  It is replaced at step 3, when the app shell is built.
*/

export default async function SetupCheckPage() {
  const games = await listSavedGames();
  /*
    Step 10 made getHeadline able to answer "there is no such run" with
    null. This page asks for a sample game, which always exists, so the
    null branch never runs here. It is still written out, because a value
    that cannot be null in practice is not the same as one the types say
    cannot be null, and this page is a check.
  */
  const result = await getHeadline("kansenkeren");
  const firstPlaytime = result?.headline.playtime[0];

  const swatches = [
    { name: "primary", value: "var(--color-primary)" },
    { name: "primary-strong", value: "var(--color-primary-strong)" },
    { name: "primary-tint", value: "var(--color-primary-tint)" },
    { name: "secondary", value: "var(--color-secondary)" },
    { name: "surface", value: "var(--color-surface)" },
  ];

  return (
    <main className={styles.page}>
      <div>
        <p className={styles.eyebrow}>Setup check</p>
        <h1 className={styles.title}>The frontend is running</h1>
      </div>

      <p className={styles.lead}>
        This page is not part of the dashboard. It confirms that the project,
        the design tokens, the type family and the mock data layer all work
        before the first screen is built.
      </p>

      <section className={styles.card}>
        <h2 className={styles.cardTitle}>Design tokens from the GP palette</h2>
        <div className={styles.swatches}>
          {swatches.map((swatch) => (
            <div key={swatch.name} className={styles.swatch}>
              <div
                className={styles.chip}
                style={{ background: swatch.value }}
              />
              <span>{swatch.name}</span>
            </div>
          ))}
        </div>
        <p className={styles.metricNote}>
          Read from the Figma variables. No colour is written in a component.
        </p>
      </section>

      <section className={styles.card}>
        <h2 className={styles.cardTitle}>Mock data behind the service boundary</h2>
        <div className={styles.metrics}>
          <div className={styles.metric}>
            <span className={styles.metricLabel}>Typical playtime</span>
            <span className={styles.metricValue}>
              {formatMinutes(firstPlaytime?.play_min.typical.median ?? null)}
            </span>
            <span className={styles.metricNote}>play time only</span>
          </div>
          <div className={styles.metric}>
            <span className={styles.metricLabel}>Inside one lesson</span>
            <span className={styles.metricValue}>
              {formatShare(firstPlaytime?.p_play_within_tolerance.typical ?? null)}
            </span>
            <span className={styles.metricNote}>share under the target</span>
          </div>
          <div className={styles.metric}>
            <span className={styles.metricLabel}>Sessions simulated</span>
            <span className={styles.metricValue}>
              {formatCount(result?.headline.games_executed ?? null)}
            </span>
            <span className={styles.metricNote}>group output needed</span>
          </div>
        </div>
        <div className={styles.callout}>
          <strong>Every value is a placeholder</strong>
          <span>
            The mock returns null for every number, which is what the backend
            returns while a run is unfinished. Null renders as XX.
          </span>
        </div>
      </section>

      <section className={styles.card}>
        <h2 className={styles.cardTitle}>Saved games from the mock</h2>
        <ul className={styles.list}>
          {games.map((game) => (
            <li key={game.id}>
              {game.name}, {game.hasReview ? "reviewed" : "not reviewed"}
            </li>
          ))}
        </ul>
        <p className={styles.metricNote}>
          Sample names from the wireframe. No InnerGames material is used.
        </p>
      </section>
    </main>
  );
}

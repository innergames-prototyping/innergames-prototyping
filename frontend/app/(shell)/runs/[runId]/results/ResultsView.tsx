"use client";

import { useState } from "react";
import {
  ButtonLink,
  FilterChip,
  MetricSlot,
  PageHeader,
  TabList,
  panelId,
  tabId,
} from "@/components";
import type { ChartGame, TabEntry } from "@/components";
import {
  insideOneLessonShare,
  mostUnfairRole,
  mostUnfairSeat,
  openQuestionCount,
  outcomeFor,
  playtimeRows,
  targetMinutes,
  timingsWereMeasured,
  typicalPlayMinutes,
  verdictFor,
} from "@/lib/api";
import type { Headline } from "@/lib/api";
import { formatMinutes, formatShare, formatVerdict } from "@/lib/format";
import { AssumptionsView } from "./views/AssumptionsView";
import { DetailsView } from "./views/DetailsView";
import { OutcomeView } from "./views/OutcomeView";
import { OverviewView } from "./views/OverviewView";
import { PlaytimeView } from "./views/PlaytimeView";
import styles from "./ResultsView.module.css";

/*
  The playtime review, from Figma node 387:288 (V5 / 04 Results).

  The wiring on that frame:

    Back to saved games   ON_CLICK NAVIGATE_TO 387:333  V5 / 05 Home With Game
    Import another game   ON_CLICK NAVIGATE_TO 387:175  V5 / 02 Import game

  Import another game is a secondary button, not a primary one. Both go
  somewhere, so both are links.

  WHAT IS STATE AND WHAT IS NOT. The data arrives already fetched, from the
  server component next door. Nothing here fetches, and nothing refetches
  when you press a tab or a player count: both of those only change which
  part of the same headline is on screen. That is why switching views is
  instant and why there is no loading state between them.

  Both choices are kept in this component rather than in the address bar. The
  trade is real and worth knowing: a URL would let somebody send a colleague
  a link straight to the outcome view for three players, and the back button
  would step through the views. Local state is simpler and matches how the
  Figma prototype treats them, which is as variants of one screen. If sharing
  a view turns out to matter, this is the one place that changes.

  The variant A and B chips are drawn because the frame draws them, and they
  do nothing because nothing behind them exists. Rather than leave two
  buttons that silently fail, both are marked unavailable, so they are
  announced as such and the keyboard can still reach them and find that out.
*/

const VIEWS: TabEntry[] = [
  { id: "overview", label: "Overview" },
  { id: "playtime", label: "Playtime" },
  { id: "assumptions", label: "Assumptions" },
  { id: "details", label: "Details" },
  { id: "outcome", label: "Outcome" },
];

const TAB_PREFIX = "results";

interface ResultsViewProps {
  headline: Headline;
  playerCounts: number[];
  games: ChartGame[];
  finishedAt: string | null;
}

export function ResultsView({
  headline,
  playerCounts,
  games,
  finishedAt,
}: ResultsViewProps) {
  const [view, setView] = useState("overview");
  const [playerCount, setPlayerCount] = useState(
    playerCounts[playerCounts.length - 1] ?? 0,
  );

  const target = targetMinutes(headline, playerCount);
  const outcome = outcomeFor(headline, playerCount);

  return (
    <>
      <PageHeader
        title={headline.game}
        subtitle="Can one session finish inside one lesson, about one hour?"
        action={
          <div className={styles.filter} role="group" aria-label="Player count">
            <span className={styles.filterLabel}>Players</span>
            {playerCounts.map((count) => (
              <FilterChip
                key={count}
                selected={count === playerCount}
                onClick={() => setPlayerCount(count)}
              >
                {count}
              </FilterChip>
            ))}
          </div>
        }
      />

      {/*
        Everything below the page header sits in the left column's width.
        The right column of the frame is empty, so it is not drawn, but the
        space it holds is kept so this screen lines up with the others.
      */}
      <div className={styles.body}>
        <div className={styles.summary}>
          <div
            className={styles.variant}
            role="group"
            aria-label="Rules variant. Comparing a second variant is not built yet."
          >
            <span className={styles.variantLabel}>Variant</span>
            <FilterChip selected aria-disabled="true">
              A
            </FilterChip>
            <FilterChip aria-disabled="true">B</FilterChip>
            <span className={styles.variantNote}>Current rules</span>
          </div>

          <div className={styles.slots}>
            <MetricSlot
              label="Typical playtime"
              value={formatMinutes(typicalPlayMinutes(headline, playerCount))}
              source="playtime median, play time only"
            />
            <MetricSlot
              label="Inside one lesson"
              value={formatShare(insideOneLessonShare(headline, playerCount))}
              source="share of sessions under the target"
            />
            <MetricSlot
              label="Verdict"
              value={formatVerdict(verdictFor(headline, playerCount))}
              source="long, on target or short"
            />
          </div>
        </div>

        <div className={styles.views}>
          <TabList
            label="Result views"
            tabs={VIEWS}
            selectedId={view}
            onSelect={setView}
            idPrefix={TAB_PREFIX}
          />

          <div
            className={styles.panel}
            role="tabpanel"
            id={panelId(TAB_PREFIX, view)}
            aria-labelledby={tabId(TAB_PREFIX, view)}
            tabIndex={0}
          >
            {view === "overview" ? (
              <OverviewView games={games} targetMin={target} />
            ) : null}

            {view === "playtime" ? (
              <PlaytimeView rows={playtimeRows(headline)} />
            ) : null}

            {view === "assumptions" ? (
              <AssumptionsView
                playerCount={playerCount}
                targetMin={target}
                tolerancePct={headline.targets.tolerance_pct}
                timingsWereMeasured={timingsWereMeasured(headline)}
                sessionsSimulated={headline.games_executed}
                openQuestions={openQuestionCount(headline)}
                totalQuestions={null}
              />
            ) : null}

            {view === "details" ? (
              <DetailsView
                sessionsSimulated={headline.games_executed}
                engineVersion={headline.engine_version_final}
                openQuestions={openQuestionCount(headline)}
                checksPassed={null}
                checksTotal={null}
                clock={headline.headline_clock}
                lastRun={finishedAt}
              />
            ) : null}

            {view === "outcome" ? (
              <OutcomeView
                outcome={outcome}
                topSeat={mostUnfairSeat(outcome)}
                topRole={mostUnfairRole(outcome)}
              />
            ) : null}
          </div>
        </div>

        <div className={styles.actions}>
          <ButtonLink kind="ghost" href="/saved-games">
            Back to saved games
          </ButtonLink>
          <ButtonLink kind="secondary" href="/import">
            Import another game
          </ButtonLink>
        </div>
      </div>
    </>
  );
}

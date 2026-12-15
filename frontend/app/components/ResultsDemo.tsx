"use client";

import { useState } from "react";
import { ResultCard, SessionChart, TabList, panelId, tabId } from "@/components";
import type { ChartGame, TabEntry } from "@/components";
import styles from "./page.module.css";

/*
  The two result components that hold state, on the component sheet.

  TabList and SessionChart both need a function passed in or keep state of
  their own, and a server component cannot hand a function to a client one,
  so the sheet needs this small client wrapper. It earns its keep: the tabs
  can be driven with the arrow keys here, and the chart can be hovered.

  MADE UP NUMBERS, SAID OUT LOUD. Every number in this prototype is null,
  which is why the real chart on the results screen draws no bars. A chart
  with no bars cannot be checked against Figma, so this copy is given
  invented minutes. They are not a measurement of anything, and the card
  says so on its face rather than only here in a comment, because the
  picture is what travels into a slide or a screenshot.
*/

const DEMO_TABS: TabEntry[] = [
  { id: "overview", label: "Overview" },
  { id: "playtime", label: "Playtime" },
  { id: "assumptions", label: "Assumptions" },
  { id: "details", label: "Details" },
  { id: "outcome", label: "Outcome" },
];

const DEMO_PREFIX = "sheet";

/* Invented minutes, so the bars have a height. Not a measurement. */
const DEMO_GAMES: ChartGame[] = [
  {
    id: "demo-1",
    name: "KansenKeren",
    typicalPlayMin: 52,
    insideOneLessonShare: 0.71,
    isCurrent: true,
  },
  {
    id: "demo-2",
    name: "Sociality",
    typicalPlayMin: 38,
    insideOneLessonShare: 0.92,
    isCurrent: false,
  },
  {
    id: "demo-3",
    name: "Third game",
    typicalPlayMin: 67,
    insideOneLessonShare: 0.34,
    isCurrent: false,
  },
];

const DEMO_TARGET = 60;

export function ResultsDemo() {
  const [selected, setSelected] = useState("overview");

  return (
    <>
      <TabList
        label="Result views, on the component sheet"
        tabs={DEMO_TABS}
        selectedId={selected}
        onSelect={setSelected}
        idPrefix={DEMO_PREFIX}
      />

      <div
        className={styles.panelSample}
        role="tabpanel"
        id={panelId(DEMO_PREFIX, selected)}
        aria-labelledby={tabId(DEMO_PREFIX, selected)}
        tabIndex={0}
      >
        The {selected} panel would be here. On the results screen this is
        where the view goes.
      </div>

      <div className={styles.chartWidth}>
        <ResultCard
          title="Session time by game"
          note="made up numbers, this sheet only"
        >
          <SessionChart games={DEMO_GAMES} targetMin={DEMO_TARGET} />
          <p className={styles.note}>
            The numbers in this chart are invented so the bars have a height.
            They measure nothing. Hover or focus a bar for its values.
          </p>
        </ResultCard>
      </div>
    </>
  );
}

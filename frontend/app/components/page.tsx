import type { Metadata } from "next";
import {
  Button,
  ButtonLink,
  Callout,
  Dropzone,
  Card,
  FilterChip,
  MetricSlot,
  NavItem,
  ResultCard,
  StatusTag,
  ProgressBar,
  StepList,
  Tab,
} from "@/components";
import { FileListDemo } from "./FileListDemo";
import { ResultsDemo } from "./ResultsDemo";
import styles from "./page.module.css";

/*
  The component sheet.

  This page is not one of the six screens. It exists so every variant can be
  seen at once and lined up against the Figma component frames, and so a
  change to a component shows up somewhere immediately.

  The states that a browser normally only shows while you are pointing at
  something are forced here with the demoState prop. That prop exists for
  this page alone. No screen passes it.
*/

export const metadata: Metadata = {
  title: "Component sheet",
};

const buttonKinds = ["primary", "secondary", "ghost"] as const;

export default function ComponentSheetPage() {
  return (
    <main className={styles.page}>
      <header className={styles.header}>
        <p className={styles.eyebrow}>STEP 2</p>
        <h1 className={styles.title}>Component sheet</h1>
        <p className={styles.lead}>
          Every base component and every state it has in Version 5. Compare
          this against the component frames in Figma, not against a screen.
        </p>
      </header>

      <section className={styles.section}>
        <h2 className={styles.sectionTitle}>Button</h2>
        <p className={styles.note}>
          Figma node 450:207. Three kinds, four states each. Hover, pressed
          and disabled are CSS states, not props.
        </p>
        <div className={styles.matrix}>
          <div className={styles.matrixHead} />
          <div className={styles.matrixHead}>Default</div>
          <div className={styles.matrixHead}>Hover</div>
          <div className={styles.matrixHead}>Pressed</div>
          <div className={styles.matrixHead}>Disabled</div>
          {buttonKinds.map((kind) => (
            <div className={styles.matrixRow} key={kind}>
              <div className={styles.matrixLabel}>{kind}</div>
              <div className={styles.cell}>
                <Button kind={kind}>Button</Button>
              </div>
              <div className={styles.cell}>
                <Button kind={kind} demoState="hover">
                  Button
                </Button>
              </div>
              <div className={styles.cell}>
                <Button kind={kind} demoState="pressed">
                  Button
                </Button>
              </div>
              <div className={styles.cell}>
                <Button kind={kind} disabled>
                  Button
                </Button>
              </div>
            </div>
          ))}
        </div>
        <p className={styles.note}>
          ButtonLink looks the same but renders a link, for a control that
          changes the page rather than doing something on it.
        </p>
        <div className={styles.row}>
          <ButtonLink href="/">Get started</ButtonLink>
          <ButtonLink href="/" kind="secondary">
            Import a game
          </ButtonLink>
          <ButtonLink href="/" kind="ghost">
            Skip
          </ButtonLink>
        </div>
      </section>

      <section className={styles.section}>
        <h2 className={styles.sectionTitle}>Chip</h2>
        <p className={styles.note}>
          Figma node 450:224. The filter chip is a button you can press. The
          status tag is a label, so it is not a button.
        </p>
        <div className={styles.row}>
          <FilterChip>4</FilterChip>
          <FilterChip demoState="hover">4</FilterChip>
          <FilterChip selected>4</FilterChip>
          <FilterChip disabled>4</FilterChip>
          <FilterChip aria-disabled="true">4</FilterChip>
          <FilterChip selected aria-disabled="true">
            A
          </FilterChip>
        </div>
        <p className={styles.note}>
          The last two are marked unavailable with aria-disabled rather than
          disabled, so they stay in the tab order and a keyboard can reach
          them and be told they are unavailable. The results screen draws its
          variant toggle that way: Figma shows the chips, and there is no
          second variant behind them yet.
        </p>
        <div className={styles.row}>
          <StatusTag>Not reviewed</StatusTag>
          <StatusTag muted>Not reviewed</StatusTag>
        </div>
      </section>

      <section className={styles.section}>
        <h2 className={styles.sectionTitle}>Tab</h2>
        <p className={styles.note}>
          Figma node 450:231. The unselected tab draws its border in the
          surface colour, so the row does not move when a tab is selected.
        </p>
        <div className={styles.row} role="tablist" aria-label="Result views">
          <Tab>Overview</Tab>
          <Tab demoState="hover">Overview</Tab>
          <Tab selected>Overview</Tab>
        </div>
      </section>

      <section className={styles.section}>
        <h2 className={styles.sectionTitle}>Nav item</h2>
        <p className={styles.note}>
          Figma node 450:241. The square is an icon tile. Version 5 draws it
          empty, so it is empty here.
        </p>
        <div className={styles.navStack}>
          <NavItem href="#">Saved games</NavItem>
          <NavItem href="#" demoState="hover">
            Saved games
          </NavItem>
          <NavItem href="#" selected>
            Saved games
          </NavItem>
        </div>
      </section>

      <section className={styles.section}>
        <h2 className={styles.sectionTitle}>Card</h2>
        <p className={styles.note}>
          Not a Figma component. The shape every screen is built from, with
          the three paddings and two radii the frames actually use.
        </p>
        <div className={styles.cardRow}>
          <Card padding="sm" radius="card" className={styles.sample}>
            <h3 className={styles.sampleTitle}>Small, 8px radius</h3>
            <p className={styles.sampleBody}>Used for side panels.</p>
          </Card>
          <Card className={styles.sample}>
            <h3 className={styles.sampleTitle}>Medium, 12px radius</h3>
            <p className={styles.sampleBody}>The usual card.</p>
          </Card>
          <Card padding="lg" className={styles.sample}>
            <h3 className={styles.sampleTitle}>Large, 12px radius</h3>
            <p className={styles.sampleBody}>The welcome card.</p>
          </Card>
        </div>
      </section>

      <section className={styles.section}>
        <h2 className={styles.sectionTitle}>Callout</h2>
        <p className={styles.note}>
          From the welcome card, node 452:199. Yellow tint behind dark text,
          grey border.
        </p>
        <div className={styles.calloutWidth}>
          <Callout title="Saved games">
            The list of games you have already prepared here. Each one opens
            its playtime review. Importing a game is optional, you can look
            around first.
          </Callout>
          <Callout title="What you can import" tone="plain">
            A rulebook, a board image and a card sheet. PDF, PNG, JPG or plain
            text. The exact list needs confirming.
          </Callout>
        </div>
      </section>

      <section className={styles.section}>
        <h2 className={styles.sectionTitle}>Step list</h2>
        <p className={styles.note}>
          From the processing screen, node 453:296. An ordered list, so the
          order is read out and not only drawn.
        </p>
        <div className={styles.row}>
          <div className={styles.stepWidth}>
            <StepList
              title="What happens next"
              steps={["Add the game files", "Prepare the run", "Read the review"]}
              current={1}
            />
          </div>
          <div className={styles.stepWidth}>
            <StepList
              title="What happens after import"
              steps={[
                "Add the game files",
                "The group tools prepare a run",
                "Read the playtime review",
              ]}
              tone="preview"
            />
          </div>
        </div>
      </section>

      <section className={styles.section}>
        <h2 className={styles.sectionTitle}>Dropzone</h2>
        <p className={styles.note}>
          Figma node 451:198. One hidden file input with two labels, so it
          works by keyboard with no JavaScript. Tab to it and the dashed box
          lights up. Drag a file over it and it turns the Figma drag over
          state, node 451:190: a solid darker orange line and a yellow wash.
          This copy of the box reports nowhere, so dropping on it does
          nothing. The one on the import screen fills the card below.
        </p>
        <div className={styles.dropzoneWidth}>
          <Dropzone
            inputId="sheet-game-files"
            title="Drag game files here"
            hint="PDF, PNG, JPG or plain text. File types need confirming."
            chooseLabel="Choose files"
            dragHint="or drag the files onto the area above"
          />
        </div>
      </section>

      <section className={styles.section}>
        <h2 className={styles.sectionTitle}>File list</h2>
        <p className={styles.note}>
          Figma node 453:220. Press Remove and the row really goes, which is
          the only way to see that focus moves to the button that took its
          place instead of falling back to the top of the page. Each button
          shows the word Remove and carries the file name as hidden text, so
          three of them are not three identical buttons to a screen reader. The sizes are null here, which is how an unknown size
          renders.
        </p>
        <div className={styles.dropzoneWidth}>
          <FileListDemo />
        </div>
      </section>

      <section className={styles.section}>
        <h2 className={styles.sectionTitle}>Progress bar</h2>
        <p className={styles.note}>
          Figma node 453:286. The three positions below are the three the
          backend can actually tell us apart, plus the one for a run with no
          honest position at all. That last bar is empty on purpose and
          carries no aria-valuenow, because a bar claiming nought percent
          would be a lie.
        </p>
        <div className={styles.dropzoneWidth}>
          <div className={styles.stack}>
            <ProgressBar fraction={0.35} label="Reading the files" />
            <ProgressBar fraction={0.75} label="Preparing the run" />
            <ProgressBar fraction={1} label="Finished" />
            <ProgressBar fraction={null} label="Not known" />
          </div>
        </div>
      </section>

      <section className={styles.section}>
        <h2 className={styles.sectionTitle}>Metric slot</h2>
        <p className={styles.note}>
          Figma node 451:221. Label, number, source line, and the little
          upright bar on the left edge. The bar sits at minus one pixel so it
          lands on top of the border rather than beside it. The slot takes
          three strings and knows nothing about playtime, which is why the
          same component carries all three numbers on the results screen.
        </p>
        <div className={styles.slotRow}>
          <MetricSlot
            label="Typical playtime"
            value="XX min"
            source="playtime median, play time only"
          />
          <MetricSlot
            label="Inside one lesson"
            value="XX%"
            source="share of sessions under the target"
          />
          <MetricSlot
            label="Verdict"
            value="XX"
            source="long, on target or short"
          />
        </div>
      </section>

      <section className={styles.section}>
        <h2 className={styles.sectionTitle}>Result card</h2>
        <p className={styles.note}>
          Nodes 455:259, 455:326, 455:360 and 482:349, which are the same
          shape four times over. A 15px heading, an optional quiet note on
          the right of it, and whatever the view puts inside. The accent tone
          is the yellow one the outcome view ends with.
        </p>
        <div className={styles.calloutWidth}>
          <div className={styles.stack}>
            <ResultCard title="Behind this result" note="target line at XX min">
              <p className={styles.sampleBody}>
                Whatever the view puts inside goes here.
              </p>
            </ResultCard>
            <ResultCard title="Do the physical pieces last the session" tone="accent">
              <p className={styles.sampleBody}>
                XX of XX piece types are enough for every session.
              </p>
            </ResultCard>
          </div>
        </div>
      </section>

      <section className={styles.section}>
        <h2 className={styles.sectionTitle}>Tab list and session chart</h2>
        <p className={styles.note}>
          Nodes 455:249 and 455:263. Click into the tabs and move with the
          left and right arrow keys, and with Home and End. Only one tab is
          in the tab order at a time, so Tab takes you through the row and
          straight on to the panel. The chart below carries invented minutes
          so the bars have a height, which the card says on its face. The
          real one on the results screen draws no bars, because every number
          in this prototype is still null.
        </p>
        <ResultsDemo />
      </section>
    </main>
  );
}

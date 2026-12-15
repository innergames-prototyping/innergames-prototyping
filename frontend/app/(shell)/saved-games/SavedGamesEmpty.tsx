import { ButtonLink, Callout, Dropzone, PageHeader, StepList, TwoColumns } from "@/components";

/*
  Saved games with nothing in it, from Figma node 387:112 (V5 / 01 Home
  Empty). Built in step 5, moved into its own file in step 9 so the page
  next door can choose between this and the list.

  This is the screen you land on with nothing imported yet, so the whole
  left column is the way in: drop files, or choose them.

  The wording is taken from the frame, including the two places where the
  designer wrote that the file types still need confirming. The backend
  takes PDFs only today, so that question is real and the screen is honest
  about it rather than promising four formats.
*/

const AFTER_IMPORT_STEPS = [
  "Add the game files",
  "The group tools prepare a run",
  "Read the playtime review",
];

export function SavedGamesEmpty() {
  return (
    <>
      <PageHeader
        title="Saved games"
        subtitle="No games here yet. Import a game to start a playtime review."
        action={<ButtonLink href="/import">Import a game</ButtonLink>}
      />

      <TwoColumns
        asideLabel="What happens after import"
        aside={
          <StepList
            title="What happens after import"
            steps={AFTER_IMPORT_STEPS}
            tone="preview"
          />
        }
      >
        <Dropzone
          inputId="game-files"
          title="Drag game files here"
          hint="PDF, PNG, JPG or plain text. File types need confirming."
          chooseLabel="Choose files"
          dragHint="or drag the files onto the area above"
        />

        <Callout title="What you can import" tone="plain" headingLevel={2}>
          A rulebook, a board image and a card sheet. PDF, PNG, JPG or plain
          text. The exact list needs confirming.
        </Callout>
      </TwoColumns>
    </>
  );
}

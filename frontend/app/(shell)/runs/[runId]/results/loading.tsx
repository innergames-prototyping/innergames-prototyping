import { PageHeader } from "@/components";

/*
  What the review screen shows while its data is on the way. See the note in
  the saved games loading file: same boundary, same reason.

  The title cannot be the game name here, because the game name is part of
  the data being waited for. Saying "Playtime review" is honest; guessing
  the name and correcting it a moment later would not be.
*/

export default function ResultsLoading() {
  return (
    <>
      <PageHeader
        title="Playtime review"
        subtitle="Reading the review."
      />
      <p role="status" aria-busy="true">
        One moment.
      </p>
    </>
  );
}

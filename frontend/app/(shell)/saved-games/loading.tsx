import { PageHeader } from "@/components";

/*
  What the saved games screen shows while its data is on the way.

  A loading file is a boundary too: the framework shows it the moment the
  route starts and swaps it for the page when the page's own data arrives.
  Without one the browser sits on the previous screen with nothing
  happening, which reads as a dead click.

  It keeps the page header, so the frame does not jump when the real screen
  replaces it, and says what is happening in one line rather than drawing
  grey boxes pretending to be rows that may not exist.

  aria-busy and role="status" are what tell a screen reader that this is a
  waiting state and not the finished page.
*/

export default function SavedGamesLoading() {
  return (
    <>
      <PageHeader title="Saved games" subtitle="Reading your games." />
      <p role="status" aria-busy="true">
        One moment.
      </p>
    </>
  );
}

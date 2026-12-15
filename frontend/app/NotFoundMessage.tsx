import { ButtonLink, PageMessage } from "@/components";

/*
  What a reader sees at an address that is not a page. Shared, because there
  are two not-found files and only one message.

  Version 5 has no frame for this. It has six frames and all six are on the
  path that works, which is what a wireframe is for. The layout is the
  welcome card's, so nothing visual is invented.
*/
export function NotFoundMessage() {
  return (
    <PageMessage
      eyebrow="Not found"
      title="That page is not here"
      actions={
        <>
          <ButtonLink href="/saved-games">Go to saved games</ButtonLink>
          <ButtonLink href="/import" kind="secondary">
            Import a game
          </ButtonLink>
        </>
      }
    >
      <p>
        The address does not match a screen in this app. It may be an old
        link, or a review that is no longer here.
      </p>
      <p>
        Your saved games are untouched. The navigation on the left goes
        everywhere this app can go.
      </p>
    </PageMessage>
  );
}

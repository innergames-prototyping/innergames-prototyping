"use client";

import { useEffect } from "react";
import { Button, ButtonLink, PageMessage } from "@/components";

/*
  What a screen in the shell shows when it throws.

  An error file is a boundary: React catches anything thrown while rendering
  the routes below it and renders this instead, rather than tearing the page
  down to a blank screen or, in development, the framework's red overlay. It
  has to be a client component, because catching is something that happens
  while the page is running.

  Two things make this more than a dead end.

  "reset" re-renders the part of the page that failed. That is the right
  first thing to offer when the cause was a request that did not get
  through, which is the likeliest cause here and often works the second
  time. It is a button, not a link: it does something on this page rather
  than going somewhere.

  "digest" is the id the framework puts on an error in production, where
  the message itself is withheld so a stack trace never reaches a reader. It
  is shown quietly so somebody reporting the problem has something to quote.
  It is never the whole message: a number on its own tells a reader nothing.

  Version 5 has no frame for this, the same as the not found page, so this
  reuses the welcome card's layout and nothing visual is invented.
*/

interface ErrorPageProps {
  error: Error & { digest?: string };
  reset: () => void;
}

export default function ShellError({ error, reset }: ErrorPageProps) {
  useEffect(() => {
    /*
      The one place this app writes to the console on purpose. Without it a
      caught error is swallowed and nobody developing the app ever sees what
      actually happened.
    */
    console.error("A screen failed to render:", error);
  }, [error]);

  return (
    <PageMessage
      eyebrow="Something went wrong"
      title="This screen could not be shown"
      actions={
        <>
          <Button onClick={reset}>Try again</Button>
          <ButtonLink href="/saved-games" kind="secondary">
            Go to saved games
          </ButtonLink>
        </>
      }
    >
      <p>
        Loading this screen failed. Nothing was changed and no files were
        sent. Trying again often works.
      </p>
      {error.digest ? <p>Reference for this problem: {error.digest}</p> : null}
    </PageMessage>
  );
}

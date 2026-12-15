import type { ReactNode } from "react";
import { notFound } from "next/navigation";
import { getRunStatus } from "@/lib/api";

/*
  One question asked once, for every screen about a run.

  "Is there a run with this id?" is not a question about the progress screen
  or about the review screen. It is a question about the whole of
  /runs/<id>, so it belongs to the layout that covers them both. Ask it
  here and neither page has to remember to.

  There is a second reason, and it is the kind of thing only a real browser
  tells you. The review screen has a loading file, which makes the framework
  start streaming the answer before the page has finished thinking. Once a
  response has started, its status code is already sent, so a notFound()
  from inside that page renders the right screen with a 200 on it. A layout
  runs before the stream opens, so the 404 goes out with it. Checked with
  curl both ways: from the page it was 200, from here it is 404.

  Why that matters: a link that is gone should say so to a monitor, a
  crawler or anything else reading the status rather than the words.

  Version 5 has no frame for a missing run. The screen it lands on is
  app/not-found.tsx, built in step 10 from the welcome card's layout.
*/

interface RunLayoutProps {
  children: ReactNode;
  params: Promise<{ runId: string }>;
}

export default async function RunLayout({ children, params }: RunLayoutProps) {
  const { runId } = await params;

  const status = await getRunStatus(runId);
  if (status === null) notFound();

  return <>{children}</>;
}

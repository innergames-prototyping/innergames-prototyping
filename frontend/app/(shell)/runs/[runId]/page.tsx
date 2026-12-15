import type { Metadata } from "next";
import { RunProgressView } from "./RunProgressView";

/*
  One run in progress, from Figma node 387:231 (V5 / 03 Processing).

  This file is split in two on purpose, and the split is worth understanding.

  The part of the URL in square brackets, [runId], is only known to the
  server, and in the App Router it arrives as a promise that has to be
  awaited. So this page is a server component whose whole job is to read the
  id out of the address and hand it over.

  Everything after that is the browser's business: asking the backend how the
  run is getting on, over and over, until it finishes. That lives in
  RunProgressView, which is a client component.

  The import screen does not need this split, because it has no id in its
  address and nothing to read on the server.

  STEP 10 MOVED THE "DOES THIS RUN EXIST" CHECK UP. It is now in
  layout.tsx next door, because it is the same question for this screen and
  for the review screen, and because a layout answers it before the
  response starts, which is what lets a missing run send a real 404. Read
  the note in that file.
*/

/*
  A fixed title. The game name is not known here: this screen is the one
  place where the run is still being read, so there is nothing to name it
  after yet.
*/
export const metadata: Metadata = {
  title: "Preparing the review",
};

interface RunPageProps {
  params: Promise<{ runId: string }>;
}

export default async function RunPage({ params }: RunPageProps) {
  const { runId } = await params;
  return <RunProgressView runId={runId} />;
}

import type { Metadata } from "next";
import ImportView from "./ImportView";

/*
  The import screen, from Figma node 387:175 (V5 / 02 Import game).

  This file exists only to carry the tab title. A page that says "use client"
  cannot export metadata, because the title has to be known on the server
  before any JavaScript runs. So the screen itself lives in ImportView, which
  is the client component, and this server component names it.
*/

export const metadata: Metadata = {
  title: "Import a game",
};

export default function ImportPage() {
  return <ImportView />;
}

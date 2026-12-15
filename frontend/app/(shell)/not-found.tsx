import type { Metadata } from "next";
import { NotFoundMessage } from "../NotFoundMessage";

/*
  Something inside the shell asked for a run, a game or a review that is not
  there, and called notFound(). The address itself was a real route, which is
  why this is the file that answers rather than the one at the root.

  No AppShell here. (shell)/layout.tsx has already drawn one around this, so
  drawing another would nest a whole second sidebar and a second <main> inside
  the first. See the note in app/not-found.tsx.
*/

export const metadata: Metadata = {
  title: "Not found",
};

export default function ShellNotFound() {
  return <NotFoundMessage />;
}

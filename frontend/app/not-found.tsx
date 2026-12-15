import type { Metadata } from "next";
import { AppShell } from "@/components";
import { NotFoundMessage } from "./NotFoundMessage";

/*
  An address with no route at all, for instance /nonsense.

  Nothing above this file lays out a page, so it draws the shell itself. A
  dead end with no sidebar is a dead end: the way out of a wrong address is
  the navigation, so the navigation has to be on the page.

  A notFound() thrown inside the shell group does NOT come here. It goes to
  (shell)/not-found.tsx, which exists because of what this file would do in
  that position: the group's layout already draws a shell, and a second one
  nested inside it gives the page two main landmarks and two copies of the
  same id. Step 12 found that by running the accessibility sweep against a
  run id the backend did not have.
*/

export const metadata: Metadata = {
  title: "Not found",
};

export default function NotFound() {
  return (
    <AppShell>
      <NotFoundMessage />
    </AppShell>
  );
}

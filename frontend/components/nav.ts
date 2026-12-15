/*
  The navigation model.

  The sidebar in Version 5 shows exactly three rows, in this order, on every
  screen. They live here as data rather than as markup, so the sidebar is a
  loop over a list instead of three copies of the same block. Adding a screen
  later means adding one line here.
*/

export interface NavEntry {
  href: string;
  label: string;
}

export const NAV_ENTRIES: NavEntry[] = [
  { href: "/", label: "Onboarding" },
  { href: "/saved-games", label: "Saved games" },
  { href: "/import", label: "Import a game" },
];

/*
  Which row is lit up.

  "/" has to match exactly, because every path starts with a slash and it
  would otherwise be active everywhere. The others also match their own
  sub-paths, so /import/something keeps "Import a game" lit.
*/
export function isNavEntryActive(pathname: string, href: string): boolean {
  if (href === "/") {
    return pathname === "/";
  }

  if (pathname === href || pathname.startsWith(`${href}/`)) {
    return true;
  }

  /*
    A run lives under /runs/<id> because a run is a thing the backend has an
    id for, matching /api/v1/extractions/{id}, not a step inside a form. So
    the address follows the backend while the lit row follows the journey,
    and these two lines are where the two are reconciled.

    Which row is lit was read off the frames, not reasoned out, and the two
    run screens do not agree:

      processing, node 387:231   Import a game is lit
      results,    node 459:241   Saved games is lit

    That is the designer drawing the journey rather than the URL. While a
    run is going you are still in the middle of importing, and Back goes to
    the import screen. Once the review exists it is a game you have, and the
    results screen's own Back button goes to Saved games. Both rows are
    right on their own screen.
  */
  if (pathname.startsWith("/runs/")) {
    const isResults = pathname.endsWith("/results");
    return isResults ? href === "/saved-games" : href === "/import";
  }

  return false;
}

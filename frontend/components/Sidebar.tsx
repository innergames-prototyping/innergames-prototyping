"use client";

import Image from "next/image";
import { usePathname } from "next/navigation";
import { USE_MOCK_DATA } from "@/lib/api/mode";
import { NavItem } from "./NavItem";
import { NAV_ENTRIES, isNavEntryActive } from "./nav";
import styles from "./Sidebar.module.css";

/*
  The left sidebar, from the Sidebar frame that every Version 5 screen
  repeats (nodes 452:182, 452:210, 453:264 and the rest). 256px wide, a 2px
  line down its right edge, the logo at the top, three rows, then a note
  pushed to the bottom.

  This is the one client component in the shell. It needs usePathname to know
  which row to light up, and a hook only runs in the browser. Everything else
  stays a server component, which is why the shell is split this way instead
  of marking the whole layout "use client".
*/

export function Sidebar() {
  const pathname = usePathname();

  return (
    <div className={styles.sidebar}>
      <Image
        className={styles.logo}
        src="/innergames-logo.png"
        alt="InnerGames"
        width={150}
        height={75}
        priority
      />

      <nav className={styles.nav} aria-label="Main">
        <ul className={styles.list}>
          {NAV_ENTRIES.map((entry) => (
            <li key={entry.href}>
              <NavItem
                href={entry.href}
                selected={isNavEntryActive(pathname, entry.href)}
              >
                {entry.label}
              </NavItem>
            </li>
          ))}
        </ul>
      </nav>

      {/*
        Figma writes this note at the bottom of the sidebar, and while the
        app runs on mock data it is simply true. Against the real backend it
        is not: files are processed and a simulation does run. So it is tied
        to the flag rather than typed in, the same way the note on the
        processing screen is.
      */}
      {USE_MOCK_DATA ? (
        <p className={styles.note}>
          Wireframe. No files are processed and no simulation runs here.
        </p>
      ) : null}
    </div>
  );
}

"use client";

import { useRef } from "react";
import type { KeyboardEvent } from "react";
import { Tab } from "./Tab";
import styles from "./TabList.module.css";

/*
  The row of tabs above the result views, from Figma node 455:249.

  A tab is not just a button that looks selected. The pattern that screen
  readers and keyboards expect has three parts, and all three are here:

    1. The row is role="tablist" and each button is role="tab" with
       aria-selected and aria-controls pointing at the panel it opens.
    2. Only one tab is in the tab order at a time. Tab moves you into the row
       and then straight out to the panel, rather than making you press Tab
       five times to get past five views. This is called a roving tabindex.
    3. Inside the row you move with the arrow keys, and Home and End jump to
       the ends.

  Moving with an arrow key also selects, rather than only moving focus. That
  is the right choice when a panel is cheap to show, which these are: nothing
  is fetched when a view changes, so there is no reason to make somebody
  press Enter as well.

  The ids are built from a prefix so two sets of tabs on one page could never
  collide. The page uses panelId to label its panel with the same string.
*/

export interface TabEntry {
  id: string;
  label: string;
}

export function tabId(prefix: string, id: string): string {
  return `${prefix}-tab-${id}`;
}

export function panelId(prefix: string, id: string): string {
  return `${prefix}-panel-${id}`;
}

interface TabListProps {
  label: string;
  tabs: TabEntry[];
  selectedId: string;
  onSelect: (id: string) => void;
  idPrefix: string;
}

export function TabList({
  label,
  tabs,
  selectedId,
  onSelect,
  idPrefix,
}: TabListProps) {
  const listRef = useRef<HTMLDivElement>(null);

  function focusTab(index: number) {
    listRef.current?.querySelectorAll("button")[index]?.focus();
  }

  function go(index: number) {
    const wrapped = (index + tabs.length) % tabs.length;
    onSelect(tabs[wrapped].id);
    focusTab(wrapped);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const current = tabs.findIndex((tab) => tab.id === selectedId);
    if (current < 0) return;

    if (event.key === "ArrowRight") {
      event.preventDefault();
      go(current + 1);
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      go(current - 1);
    } else if (event.key === "Home") {
      event.preventDefault();
      go(0);
    } else if (event.key === "End") {
      event.preventDefault();
      go(tabs.length - 1);
    }
  }

  return (
    <div
      className={styles.list}
      role="tablist"
      aria-label={label}
      ref={listRef}
      onKeyDown={handleKeyDown}
    >
      {tabs.map((tab) => {
        const isSelected = tab.id === selectedId;
        return (
          <Tab
            key={tab.id}
            id={tabId(idPrefix, tab.id)}
            /*
              aria-controls only on the selected tab, because only the
              selected panel is on the page. The other four panels are not
              rendered at all, so naming their ids here would point every
              unselected tab at something that does not exist, which is worse
              than saying nothing. scripts/check-a11y found exactly that.
            */
            aria-controls={isSelected ? panelId(idPrefix, tab.id) : undefined}
            selected={isSelected}
            tabIndex={isSelected ? 0 : -1}
            onClick={() => onSelect(tab.id)}
          >
            {tab.label}
          </Tab>
        );
      })}
    </div>
  );
}

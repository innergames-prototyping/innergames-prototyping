import { createContext, useContext, useLayoutEffect } from 'react';

/** The items of the sidebar. */
export type NavItem = 'onboarding' | 'games' | 'import';

/** Lets a screen set the current sidebar item when its address does not tell it. */
export const CurrentNavContext = createContext<(item: NavItem | null) => void>(() => undefined);

/**
 * Marks a sidebar item as current while the screen shows. A run screen uses it: a run that is busy
 * belongs to "Import a game", a run that ended to "Saved games".
 */
export function useCurrentNav(item: NavItem): void {
  const setItem = useContext(CurrentNavContext);
  // Before the paint, so the sidebar never shows the wrong item.
  useLayoutEffect(() => {
    setItem(item);
    return () => {
      setItem(null);
    };
  }, [setItem, item]);
}

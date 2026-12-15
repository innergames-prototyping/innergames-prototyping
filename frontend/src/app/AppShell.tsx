import { useState } from 'react';
import { Link, Outlet, useLocation } from 'react-router';
import { CurrentNavContext, type NavItem } from './currentNav';

const ITEMS: { item: NavItem; label: string; to: string }[] = [
  { item: 'onboarding', label: 'Onboarding', to: '/' },
  { item: 'games', label: 'Saved games', to: '/games' },
  { item: 'import', label: 'Import a game', to: '/import' },
];

/** The sidebar and the main area around every screen. */
export function AppShell() {
  const [screenItem, setScreenItem] = useState<NavItem | null>(null);
  const { pathname } = useLocation();
  const current = screenItem ?? ITEMS.find((entry) => entry.to === pathname)?.item;

  return (
    <div className="app">
      <nav className="nav" aria-label="InnerGames">
        <div className="brand">InnerGames</div>
        <div className="brand-sub">Playtime review</div>
        <ul className="nav-list">
          {ITEMS.map(({ item, label, to }) => (
            <li key={item}>
              <Link
                to={to}
                className={item === current ? 'nav-item is-current' : 'nav-item'}
                aria-current={item === current ? 'page' : undefined}
              >
                <span className="icon-box" aria-hidden="true" />
                {label}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
      <main className="main">
        <CurrentNavContext value={setScreenItem}>
          <Outlet />
        </CurrentNavContext>
      </main>
    </div>
  );
}

import { Link } from 'react-router';

export type Tab = { label: string; to: string; isCurrent: boolean };

type TabsProps = { label: string; tabs: Tab[] };

/** Links that look like tabs, one for each view of a screen. */
export function Tabs({ label, tabs }: TabsProps) {
  return (
    <nav className="tabs" aria-label={label}>
      {tabs.map((tab) => (
        <Link
          key={tab.to}
          to={tab.to}
          className={tab.isCurrent ? 'tab is-current' : 'tab'}
          aria-current={tab.isCurrent ? 'page' : undefined}
        >
          {tab.label}
        </Link>
      ))}
    </nav>
  );
}

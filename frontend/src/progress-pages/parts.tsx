import type { ReactNode } from 'react'
import type { Estimate } from './types'

export function Shell(props: {
  title: ReactNode
  subtitle: ReactNode
  children: ReactNode
  aside?: ReactNode
}) {
  return (
    <div className="ig-app">
      <nav className="ig-nav">
        <div className="ig-brand">InnerGames</div>
        <div className="ig-brand-sub">Playtime review</div>
        <ul>
          <li>
            <span className="ig-box" /> Onboarding
          </li>
          <li>
            <span className="ig-box" /> Saved games
          </li>
          <li className="ig-on">
            <span className="ig-box" /> Import a game
          </li>
        </ul>
        <p className="ig-nav-foot">Scaffolding: a progress page on a real run.</p>
      </nav>
      <main className="ig-main">
        <header className="ig-head">
          <h1>{props.title}</h1>
          <p>{props.subtitle}</p>
        </header>
        <div className={props.aside ? 'ig-cols' : ''}>
          <div className="ig-col">{props.children}</div>
          {props.aside && <aside className="ig-col">{props.aside}</aside>}
        </div>
      </main>
    </div>
  )
}

export function Card(props: {
  title?: ReactNode
  extra?: ReactNode
  className?: string
  children: ReactNode
}) {
  return (
    <section className={`ig-card ${props.className ?? ''}`}>
      {(props.title || props.extra) && (
        <header>
          <h2>{props.title}</h2>
          {props.extra}
        </header>
      )}
      {props.children}
    </section>
  )
}

export function Bar(props: { done: number; total: number | null | undefined; tone?: 'yellow' }) {
  const unknown = !props.total
  const share = unknown ? 0 : Math.min(1, props.done / props.total!)
  return (
    <div className="ig-bar">
      <div
        className={`ig-bar-fill ${unknown ? 'ig-bar-unknown' : ''} ${props.tone === 'yellow' ? 'ig-yellow' : ''}`}
        style={unknown ? undefined : { width: `${share * 100}%` }}
      />
    </div>
  )
}

// Where the estimate comes from, in the cream box of the design.
export function HowSure({ estimate }: { estimate: Estimate }) {
  return (
    <div className="ig-sure">
      <strong>How sure is this</strong>
      <p>{estimate.basis}.</p>
    </div>
  )
}

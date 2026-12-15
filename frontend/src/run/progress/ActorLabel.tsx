export type Actor = 'ai' | 'readers' | 'tool' | 'you';

const ACTOR_NAMES: Record<Actor, string> = {
  ai: 'AI',
  readers: 'Readers',
  tool: 'Tool',
  you: 'You',
};

/** Who did something, as a label. */
export function ActorLabel({ actor }: { actor: Actor }) {
  return <span className={`actor actor-${actor}`}>{ACTOR_NAMES[actor]}</span>;
}

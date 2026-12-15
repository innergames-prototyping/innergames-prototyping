import { fileUrl } from '../../api/runs';
import { Card } from '../../components/Card';
import { classNames } from '../../components/classNames';
import { useRunContext } from '../../run/RunContext';
import type { RulebookPage } from './readingLinks';

/** The pages the rules text was read from. Each opens in full size. */
export function RulebookCard({ pages }: { pages: RulebookPage[] }) {
  const { run } = useRunContext();
  return (
    <Card title="The rulebook">
      <div className="pieces">
        {pages.map((page) => (
          <figure key={page.key} className={classNames('piece', page.isFlagged && 'is-flagged')}>
            <a href={fileUrl(run.id, page.image)} target="_blank" rel="noreferrer">
              <img
                src={fileUrl(run.id, page.preview)}
                alt={`Page ${String(page.number)}`}
                loading="lazy"
              />
            </a>
            <figcaption>p. {page.number}</figcaption>
          </figure>
        ))}
      </div>
      <p className="small muted mt-2">Open a page to compare it with the text.</p>
    </Card>
  );
}

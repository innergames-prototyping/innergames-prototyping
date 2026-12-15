import type { ActivityFeed, Flag, LogEntry, Region } from '../../api/types';
import { Chip } from '../../components/Chip';
import { TechnicalDetail } from '../../components/TechnicalDetail';
import { DesignGrid } from './DesignGrid';
import type { LogLine } from './logbook';
import { LogItem } from './LogItem';
import { OutcomeKey } from './OutcomeKey';
import { Piece } from './Piece';
import { pictureCaption, resultChip, shownValue } from './readingWords';
import { SaidText } from './SaidText';
import { plural } from '../../format/format';

/** The designs a line of grouping shows; the rest is a count. */
const GROUP_LIMIT = 10;

type ReadingLineProps = { line: LogLine; activity: ActivityFeed };

/** One line of a round of the reading. */
export function ReadingLine({ line, activity }: ReadingLineProps) {
  switch (line.type) {
    case 'entry':
      return <EntryLine entry={line.entry} activity={activity} />;
    case 'designs':
      return (
        <LogItem at={line.at} actor="readers">
          <p>Read {line.readCount} designs</p>
          <DesignGrid designs={line.designs} shouldShowOutcome />
          <OutcomeKey />
        </LogItem>
      );
    case 'regions':
      return <RegionsLine at={line.at} regions={line.regions} />;
    case 'flags':
      return <FlagsLine at={line.at} flags={line.flags} activity={activity} />;
    case 'stopped':
      return (
        <LogItem at={line.at} actor="you">
          <p>Stopped the run</p>
        </LogItem>
      );
  }
}

function EntryLine({ entry, activity }: { entry: LogEntry; activity: ActivityFeed }) {
  const detail = [entry.tool === 'Bash' ? `$ ${entry.input}` : entry.input, entry.output]
    .filter((part) => part.trim() !== '' && part !== '$ ')
    .join('\n');
  return (
    <LogItem at={entry.at} actor={entry.actor}>
      {entry.kind === 'message' ? (
        <SaidText text={entry.result || entry.text} />
      ) : (
        <p>{entry.result || entry.text}</p>
      )}
      <EntryPictures entry={entry} activity={activity} />
      {detail !== '' && <TechnicalDetail detail={detail} />}
    </LogItem>
  );
}

/** What a line of the AI or the tool made: pages, designs, kinds or result files. */
function EntryPictures({ entry, activity }: { entry: LogEntry; activity: ActivityFeed }) {
  if (entry.commands.includes('group') && activity.designs.length > 0) {
    return <DesignGrid designs={activity.designs} shouldShowCount limit={GROUP_LIMIT} />;
  }
  if (entry.commands.includes('assemble') && activity.results.length > 0) {
    return (
      <div className="row gap-2">
        {activity.results.map((file) => (
          <Chip key={file.path} variant="plain">
            {resultChip(file)}
          </Chip>
        ))}
      </div>
    );
  }
  if (entry.tool === 'Write' && entry.input.endsWith('config.json') && activity.kinds.length > 0) {
    return (
      <div className="row gap-2">
        {activity.kinds.map((kind) => (
          <Chip key={kind.id}>{kind.name}</Chip>
        ))}
      </div>
    );
  }
  if (entry.images.length === 0) return null;
  return (
    <div className="pieces is-row">
      {entry.images.map((image) => (
        <Piece key={image} image={image} caption={pictureCaption(activity.documents, image)} />
      ))}
    </div>
  );
}

function RegionsLine({ at, regions }: { at: string; regions: Region[] }) {
  const latest = regions
    .toSorted((one, other) => (one.read_at ?? '').localeCompare(other.read_at ?? ''))
    .at(-1);
  return (
    <LogItem at={at} actor="readers">
      <p>
        Read {regions.length} rules {plural(regions.length, 'block')}
      </p>
      <div className="pieces is-row">
        {regions.map((region) => (
          <Piece
            key={region.number}
            image={region.image}
            caption={
              region.page === null
                ? `Block ${String(region.number + 1)}`
                : `p. ${String(region.page)}`
            }
          />
        ))}
      </div>
      {latest?.text && <p className="quote">{latest.text}</p>}
    </LogItem>
  );
}

type FlagsLineProps = { at: string; flags: Flag[]; activity: ActivityFeed };

function FlagsLine({ at, flags, activity }: FlagsLineProps) {
  const count = flags.length;
  return (
    <LogItem at={at} actor="ai">
      <p>
        Settles {count} {plural(count, 'disagreement')}
      </p>
      {flags.map((flag) => {
        const design = activity.designs.find((one) => one.id === flag.target);
        const readers = flag.versions.map((version) => `“${shownValue(version)}”`).join(' / ');
        return (
          <div key={flag.id} className="votes">
            <Piece
              image={flag.image ?? design?.image ?? null}
              alt={design?.title ?? ''}
              className="is-flagged"
            />
            <div className="small">
              <p>
                <span className="strong">Readers:</span> {readers || flag.text}
              </p>
              <p>
                <span className="strong">Kept:</span> {shownValue(flag.resolution)}. {flag.reason}
              </p>
            </div>
          </div>
        );
      })}
    </LogItem>
  );
}

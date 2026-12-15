import type { ActivityFeed } from '../../api/types';
import { Chapter } from './Chapter';
import { chapterTime } from './chapterTime';
import { roundChapters, roundHeading, shownLine } from './logbook';
import { LogList } from './LogList';
import { ReadingLine } from './ReadingLine';

type RoundChaptersProps = {
  activity: ActivityFeed;
  /** The reading goes on: its active round is the current chapter. */
  isLive: boolean;
  /** When the person stopped the run during the reading. */
  stoppedAt?: string;
};

/** The rounds of the reading, newest on top. */
export function RoundChapters({ activity, isLive, stoppedAt }: RoundChaptersProps) {
  return roundChapters(activity, stoppedAt).map(({ round, lines }) => {
    const isCurrent = isLive && round.state === 'active';
    return (
      <Chapter
        key={round.number}
        badge={round.number}
        title={roundHeading(round)}
        time={chapterTime(round.started, round.ended, isCurrent)}
        isCurrent={isCurrent}
      >
        <LogList
          isFolded={!isCurrent}
          shown={shownLine(lines)}
          lines={lines.map((line, index) => (
            <ReadingLine
              key={`${line.type}-${line.at}-${String(index)}`}
              line={line}
              activity={activity}
            />
          ))}
        />
      </Chapter>
    );
  });
}

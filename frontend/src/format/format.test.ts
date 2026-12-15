import { describe, expect, it } from 'vitest';
import * as format from './format';

// Local time, because the screens show the time of the computer they run on.
const at = new Date(2026, 11, 11, 15, 3).toISOString();

describe('format', () => {
  it.each([
    [format.formatMinutes(27.6), '28 min'],
    [format.formatPercent(0.2155), '22%'],
    [format.formatPercent(0.004), '0.4%'],
    [format.formatPercent(0.9996), '99.9%'],
    [format.formatPercent(1), '100%'],
    [format.formatPercent(0), '0%'],
    [format.formatCount(6621), '6,621'],
    [format.formatSeconds(480), '8:00'],
    [format.formatSeconds(9.6), '0:10'],
    [format.formatDuration(72 * 60), '1 h 12 min'],
    [format.formatDuration(18 * 60 + 20), '18 min'],
    [format.formatDuration(40), '1 min'],
    [format.formatDuration(120 * 60), '2 h'],
    [format.formatCost(7.184), '$7.18'],
    [format.formatFileSize(2_100_000), '2.1 MB'],
    [format.formatFileSize(400), '0.1 MB'],
    [format.formatTime(at), '15:03'],
    [format.formatDate(at), '11 Dec'],
    [format.formatDateTime(at), '11 Dec, 15:03'],
    [format.formatCountOf(1, 'piece'), '1 piece'],
    [format.formatCountOf(51, 'piece'), '51 pieces'],
    [format.formatCountOf(2, 'entry', 'entries'), '2 entries'],
    [format.plural(0, 'line'), 'lines'],
  ])('writes %s', (written, expected) => {
    expect(written).toBe(expected);
  });

  it('shows a value the run does not know as a dash, not as 0', () => {
    expect(format.formatMinutes(null)).toBe('–');
    expect(format.formatPercent(undefined)).toBe('–');
    expect(format.formatCost(null)).toBe('–');
  });
});

import { describe, expect, it } from 'vitest';
import { formatPlayers } from './playTimeWords';

describe('formatPlayers', () => {
  it.each([
    [1, '1 player'],
    [4, '4 players'],
  ])('writes %s', (playerCount, written) => {
    expect(formatPlayers(playerCount)).toBe(written);
  });
});

import { describe, expect, it } from 'vitest';
import { sampleActivity, sampleDesign } from '../../test/sampleActivity';
import type { Component } from './fieldWords';
import { designOf } from './readingLinks';

const tile = (shape: string): Component => ({
  kind: 'map_tile',
  title: 'Map Tiles',
  count: 8,
  fields: { tile_shape: shape },
});

const feed = sampleActivity({
  designs: [
    sampleDesign('d001', 'Cross', { kind: 'map_tile' }),
    sampleDesign('d002', 'Corner', { kind: 'map_tile' }),
    sampleDesign('d003', 'Corner', { kind: 'map_tile' }),
    sampleDesign('d004', 'Bat', { kind: 'room_card' }),
  ],
});

describe('designOf', () => {
  it('finds the one design with the kind and title of the piece', () => {
    const bat: Component = { kind: 'room_card', title: 'Bat', count: 1 };
    expect(designOf(feed, bat)?.id).toBe('d004');
  });

  it('finds the one design whose title is a field value of the piece', () => {
    expect(designOf(feed, tile('Cross'))?.id).toBe('d001');
  });

  it('does not guess when more than one design or none has the value', () => {
    expect(designOf(feed, tile('Corner'))).toBeNull();
    expect(designOf(feed, tile('Straight'))).toBeNull();
  });

  it('does not match a field value of a design of another kind', () => {
    const bat: Component = { kind: 'map_tile', title: 'Map Tiles', count: 1, fields: { x: 'Bat' } };
    expect(designOf(feed, bat)).toBeNull();
  });
});

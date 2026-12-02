import { describe, expect, it } from 'vitest';

import type { SavedDream } from '$lib/ipc';

import { dreamCount, dreamedAt, dreamTitle } from './labels';

const FOLDER = '2026-12-01 21.33.10';

function saved(prompts: string[]): SavedDream {
  return {
    id: FOLDER,
    folder: `/dreams/${FOLDER}`,
    image: `/dreams/${FOLDER}/dream.png`,
    video: `/dreams/${FOLDER}/dream.mp4`,
    recipe: {
      settings: {
        prompts,
        vqgan: 'imagenet-16384',
        perceptors: ['vit-b-32'],
        width: 512,
        height: 288,
        iterations: 300,
        stepSize: 0.1,
        cutouts: 64,
        cutPower: 1,
        seed: 7,
        initImage: 'start.png',
        initWeight: 0.5,
      },
      width: 512,
      height: 288,
      finalLoss: 0.8,
    },
  };
}

describe('dreamTitle', () => {
  it('names a dream by its prompts, as they were typed', () => {
    expect(dreamTitle(saved(['a lighthouse', 'fog:-0.5']))).toBe('a lighthouse | fog:-0.5');
  });

  it('names a dream saved without a prompt by its folder', () => {
    expect(dreamTitle(saved([]))).toBe(FOLDER);
  });
});

describe('dreamCount', () => {
  it('counts one dream, and several, in plain English', () => {
    expect(dreamCount(1)).toBe('1 dream');
    expect(dreamCount(12)).toBe('12 dreams, newest first');
  });
});

describe('dreamedAt', () => {
  it('reads when a dream began from its folder, in the computer’s own time', () => {
    const owl = { ...saved(['an owl']), id: '2026-12-01 21.33.10 an owl' };
    expect(dreamedAt(owl)).toEqual(new Date(2026, 11, 1, 21, 33, 10));
  });

  it('knows no date for a folder named otherwise', () => {
    expect(dreamedAt({ ...saved([]), id: 'an owl' })).toBeNull();
  });
});

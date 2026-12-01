import { describe, expect, it } from 'vitest';

import type { Device, Guide } from '$lib/engine';

import {
  defaultLab,
  formatOf,
  fromRecipe,
  promptsOf,
  qualityOf,
  recipe,
  shape,
  startingQuality,
  withQuality,
} from './recipe';

const GIB = 1024 ** 3;

const GUIDE: Guide = {
  side: { minimum: 64, maximum: 2048, default: 400 },
  iterations: { minimum: 1, maximum: 5000, default: 300 },
  cutouts: { minimum: 1, maximum: 256, default: 64 },
  stepSize: 0.1,
  cutPower: 1,
  maxCutPower: 10,
  qualities: {
    sketch: { perceptors: ['vit-b-32'], iterations: 200, cutouts: 40, memoryBytes: 5.4 * GIB },
    normal: {
      perceptors: ['vit-b-32', 'vit-b-16'],
      iterations: 350,
      cutouts: 40,
      memoryBytes: 8.2 * GIB,
    },
    fine: {
      perceptors: ['rn50', 'vit-b-32', 'vit-b-16'],
      iterations: 500,
      cutouts: 40,
      memoryBytes: 10.3 * GIB,
    },
  },
};

/** An NVIDIA card with this much memory, as the engine describes it. */
const card = (gib: number): Device => ({ kind: 'cuda', name: 'test', memoryBytes: gib * GIB });
// Room for the normal quality, not the fine one.
const MIDDLE_CARD = card(10);

describe('promptsOf', () => {
  it('splits prompts the way the 2021 notebooks did, keeping weights', () => {
    expect(promptsOf(' a dark forest:1 |  fog:-0.5 | ')).toEqual(['a dark forest:1', 'fog:-0.5']);
  });
});

describe('shape', () => {
  it('offers the collection’s widescreen, its portrait, and the engine’s square', () => {
    expect(shape('widescreen', GUIDE)).toEqual({ width: 512, height: 288 });
    expect(shape('portrait', GUIDE)).toEqual({ width: 288, height: 512 });
    expect(shape('square', GUIDE)).toEqual({ width: 400, height: 400 });
  });
});

describe('formatOf', () => {
  it('recognizes each shape a dream can be saved in', () => {
    expect(formatOf({ width: 512, height: 288 })).toBe('widescreen');
    expect(formatOf({ width: 288, height: 512 })).toBe('portrait');
    expect(formatOf({ width: 400, height: 400 })).toBe('square');
  });
});

describe('recipe', () => {
  it('drops the starting image’s weight when there is no starting image', () => {
    const lab = { ...defaultLab(GUIDE, MIDDLE_CARD), initWeight: 0.5 };
    const settings = recipe('a lighthouse', shape('square', GUIDE), lab);
    expect(settings.prompts).toEqual(['a lighthouse']);
    expect(settings.iterations).toBe(350);
    expect(settings.initWeight).toBe(0);
  });

  it('round-trips through a saved recipe, seed included', () => {
    const lab = { ...defaultLab(GUIDE, MIDDLE_CARD), seed: 7, cutouts: 32 };
    const again = fromRecipe(recipe('a lighthouse | fog:-0.5', shape('widescreen', GUIDE), lab));
    expect(again.text).toBe('a lighthouse | fog:-0.5');
    expect(again.lab).toEqual(lab);
  });
});

describe('quality', () => {
  it('starts at the finest quality the graphics card has the memory for', () => {
    expect(startingQuality(GUIDE, card(8))).toBe('sketch');
    expect(startingQuality(GUIDE, MIDDLE_CARD)).toBe('normal');
    expect(startingQuality(GUIDE, card(12))).toBe('fine');
    expect(qualityOf(defaultLab(GUIDE, MIDDLE_CARD), GUIDE)).toBe('normal');
  });

  it('starts at the quickest where the memory is unknown or too small', () => {
    expect(startingQuality(GUIDE, null)).toBe('sketch');
    expect(startingQuality(GUIDE, { kind: 'cpu', name: 'test', memoryBytes: null })).toBe('sketch');
    expect(startingQuality(GUIDE, card(4))).toBe('sketch');
  });

  it('sets the critics, iterations and cutouts, and leaves the rest alone', () => {
    const lab = withQuality({ ...defaultLab(GUIDE, MIDDLE_CARD), seed: 7 }, GUIDE.qualities.fine);
    expect(qualityOf(lab, GUIDE)).toBe('fine');
    expect(lab.seed).toBe(7);
  });

  it('recognizes a quality whatever order its critics are in', () => {
    const lab = { ...defaultLab(GUIDE, MIDDLE_CARD), perceptors: ['vit-b-16', 'vit-b-32'] };
    expect(qualityOf(lab, GUIDE)).toBe('normal');
  });

  it('names no quality once the lab is changed by hand', () => {
    expect(qualityOf({ ...defaultLab(GUIDE, MIDDLE_CARD), iterations: 351 }, GUIDE)).toBeNull();
    expect(
      qualityOf({ ...defaultLab(GUIDE, MIDDLE_CARD), perceptors: ['vit-b-32'] }, GUIDE),
    ).toBeNull();
  });

  it('does not take the order of the qualities from the guide, whose keys arrive sorted', () => {
    const { sketch, normal, fine } = GUIDE.qualities;
    const sorted: Guide = { ...GUIDE, qualities: { fine, normal, sketch } };
    expect(startingQuality(sorted, null)).toBe('sketch');
    expect(startingQuality(sorted, MIDDLE_CARD)).toBe('normal');
    expect(startingQuality(sorted, card(12))).toBe('fine');
  });
});

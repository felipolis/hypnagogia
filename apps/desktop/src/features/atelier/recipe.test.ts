import { describe, expect, it } from 'vitest';

import type { Device, DreamSettings, Guide } from '$lib/engine';

import {
  defaultLab,
  formatOf,
  fromRecipe,
  promptsOf,
  type Lab,
  qualityOf,
  type Recipe,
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
  maxStepSize: 1,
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

/** The settings of a recipe the lab can make; fails the test when it cannot. */
function settingsOf(result: Recipe): DreamSettings {
  if (!result.ok) {
    throw new Error(result.problem);
  }
  return result.settings;
}

const recipeFor = (lab: Lab): Recipe => recipe('a lighthouse', shape('square', GUIDE), lab, GUIDE);

describe('recipe', () => {
  it('drops the starting image’s weight when there is no starting image', () => {
    const lab = { ...defaultLab(GUIDE, MIDDLE_CARD), initWeight: 0.5 };
    const settings = settingsOf(recipeFor(lab));
    expect(settings.prompts).toEqual(['a lighthouse']);
    expect(settings.iterations).toBe(350);
    expect(settings.initWeight).toBe(0);
  });

  it('round-trips through a saved recipe, seed included', () => {
    const lab = { ...defaultLab(GUIDE, MIDDLE_CARD), fixedSeed: true, seed: 7, cutouts: 32 };
    const settings = settingsOf(
      recipe('a lighthouse | fog:-0.5', shape('widescreen', GUIDE), lab, GUIDE),
    );
    const again = fromRecipe(settings);
    expect(again.text).toBe('a lighthouse | fog:-0.5');
    expect(again.lab).toEqual(lab);
  });

  it('asks for a new random seed unless a seed is fixed, whatever the seed field holds', () => {
    const lab = { ...defaultLab(GUIDE, MIDDLE_CARD), fixedSeed: false, seed: 7 };
    expect(settingsOf(recipeFor(lab)).seed).toBeNull();
  });

  it('takes the engine’s bounds themselves', () => {
    const lab: Lab = {
      ...defaultLab(GUIDE, MIDDLE_CARD),
      iterations: GUIDE.iterations.maximum,
      cutouts: GUIDE.cutouts.minimum,
      stepSize: GUIDE.maxStepSize,
      cutPower: GUIDE.maxCutPower,
      fixedSeed: true,
      seed: 0,
      initImage: 'start.png',
      initWeight: 0,
    };
    expect(recipeFor(lab).ok).toBe(true);
  });

  it('ignores the weight field while there is no starting image', () => {
    const lab = { ...defaultLab(GUIDE, MIDDLE_CARD), initImage: null, initWeight: null };
    expect(recipeFor(lab).ok).toBe(true);
  });

  it.each<[string, Partial<Lab>]>([
    ['empty iterations', { iterations: null }],
    ['no iterations', { iterations: 0 }],
    ['too many iterations', { iterations: GUIDE.iterations.maximum + 1 }],
    ['a fraction of an iteration', { iterations: 12.5 }],
    ['empty cutouts', { cutouts: null }],
    ['too many cutouts', { cutouts: GUIDE.cutouts.maximum + 1 }],
    ['a step size of 0', { stepSize: 0 }],
    ['a step size above the engine’s', { stepSize: GUIDE.maxStepSize + 0.5 }],
    ['an empty step size', { stepSize: null }],
    ['a cut power of 0', { cutPower: 0 }],
    ['a cut power above the engine’s', { cutPower: GUIDE.maxCutPower + 1 }],
    ['a negative seed', { fixedSeed: true, seed: -1 }],
    ['a fractional seed', { fixedSeed: true, seed: 1.5 }],
    [
      'a seed JavaScript cannot hold exactly',
      { fixedSeed: true, seed: Number.MAX_SAFE_INTEGER + 1 },
    ],
    ['an empty fixed seed', { fixedSeed: true, seed: null }],
    ['a negative image weight', { initImage: 'start.png', initWeight: -1 }],
    ['an empty image weight', { initImage: 'start.png', initWeight: null }],
  ])('refuses %s, saying why', (_, change) => {
    const result = recipeFor({ ...defaultLab(GUIDE, MIDDLE_CARD), ...change });
    expect(result.ok).toBe(false);
    expect(result).toHaveProperty('problem');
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
    const lab = withQuality(
      { ...defaultLab(GUIDE, MIDDLE_CARD), fixedSeed: true, seed: 7 },
      GUIDE.qualities.fine,
    );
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

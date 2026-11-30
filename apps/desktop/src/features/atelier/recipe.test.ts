import { describe, expect, it } from 'vitest';

import type { Guide } from '$lib/engine';

import { defaultLab, formatOf, fromRecipe, promptsOf, recipe, shape } from './recipe';

const GUIDE: Guide = {
  side: { minimum: 64, maximum: 2048, default: 400 },
  iterations: { minimum: 1, maximum: 5000, default: 300 },
  cutouts: { minimum: 1, maximum: 256, default: 64 },
  stepSize: 0.1,
  cutPower: 1,
  maxCutPower: 10,
};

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
    const lab = { ...defaultLab(GUIDE), initWeight: 0.5 };
    const settings = recipe('a lighthouse', shape('square', GUIDE), lab);
    expect(settings.prompts).toEqual(['a lighthouse']);
    expect(settings.iterations).toBe(300);
    expect(settings.initWeight).toBe(0);
  });

  it('round-trips through a saved recipe, seed included', () => {
    const lab = { ...defaultLab(GUIDE), seed: 7, cutouts: 32 };
    const again = fromRecipe(recipe('a lighthouse | fog:-0.5', shape('widescreen', GUIDE), lab));
    expect(again.text).toBe('a lighthouse | fog:-0.5');
    expect(again.lab).toEqual(lab);
  });
});

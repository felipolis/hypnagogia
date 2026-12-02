import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { describe, expect, it } from 'vitest';

import { Recipe } from './recipe';

const RECIPES = fileURLToPath(new URL('../../../../collection/recipes/', import.meta.url));

const recipeFiles = readdirSync(RECIPES, { recursive: true, encoding: 'utf8' })
  .filter((path) => path.endsWith('.json'))
  .sort();

const VALID = {
  prompts: ['a lighthouse in a sea of clouds'],
  vqgan: 'imagenet-16384',
  perceptors: ['vit-b-32'],
  width: 512,
  height: 288,
  iterations: 300,
  stepSize: 0.1,
  cutouts: 64,
  cutPower: 1,
  seed: 7,
  initImage: null,
  initWeight: 0,
};

describe('Recipe', () => {
  it('finds the collection', () => {
    expect(recipeFiles.length).toBeGreaterThan(0);
  });

  it.each(recipeFiles)('reads %s', (path) => {
    const result = Recipe.safeParse(JSON.parse(readFileSync(join(RECIPES, path), 'utf8')));
    expect(result.error).toBeUndefined();
  });

  it.each([
    ['no prompt', { prompts: [] }],
    ['the same critic twice', { perceptors: ['vit-b-32', 'vit-b-32'] }],
    ['a side the engine cannot dream', { width: 4096 }],
    ['too many iterations', { iterations: 5001 }],
    ['a step past 1', { stepSize: 1.5 }],
    ['a seed JavaScript cannot read exactly', { seed: Number.MAX_SAFE_INTEGER + 1 }],
    ['a setting the engine does not know', { perceptor: 'vit-b-32' }],
  ])('refuses %s', (_case, change) => {
    expect(Recipe.safeParse({ ...VALID, ...change }).success).toBe(false);
  });

  it('accepts the example it changes', () => {
    expect(Recipe.safeParse(VALID).success).toBe(true);
  });
});

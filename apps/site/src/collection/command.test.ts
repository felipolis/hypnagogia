import { describe, expect, it } from 'vitest';

import { dreamCommand } from './command';
import type { Recipe } from './recipe';

const RECIPE: Recipe = {
  prompts: ['a lighthouse in a sea of clouds', 'fog:-0.5'],
  vqgan: 'gumbel-8192',
  perceptors: ['vit-b-32', 'vit-b-16'],
  width: 512,
  height: 288,
  iterations: 350,
  stepSize: 0.2,
  cutouts: 40,
  cutPower: 1.5,
  seed: 2021,
  initImage: null,
  initWeight: 0,
};

describe('dreamCommand', () => {
  it('writes out every setting, from the engine’s folder', () => {
    expect(dreamCommand(RECIPE)).toBe(
      [
        'cd engine',
        "uv run hypnagogia dream 'a lighthouse in a sea of clouds | fog:-0.5' \\",
        '  --vqgan gumbel-8192 --perceptor vit-b-32 vit-b-16 \\',
        '  --size 512x288 --iterations 350 \\',
        '  --step-size 0.2 --cutouts 40 --cut-power 1.5 \\',
        '  --seed 2021 --out dream',
      ].join('\n'),
    );
  });

  it('quotes a prompt so the shell reads it as written', () => {
    const command = dreamCommand({ ...RECIPE, prompts: ["the sailor's $HOME `at` night"] });
    expect(command).toContain(`dream 'the sailor'\\''s $HOME \`at\` night' \\`);
  });
});

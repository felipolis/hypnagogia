import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';

import { describe, expect, it } from 'vitest';

import { THEME_COLOR } from './site';

const NIGHT = /--color-night:\s*(#[\da-f]{6})\s*;/i;

describe('THEME_COLOR', () => {
  it('is the design system’s night', () => {
    const tokens = readFileSync(
      createRequire(import.meta.url).resolve('@hypnagogia/design/tokens.css'),
      'utf8',
    );
    expect(NIGHT.exec(tokens)?.[1]).toBe(THEME_COLOR);
  });
});

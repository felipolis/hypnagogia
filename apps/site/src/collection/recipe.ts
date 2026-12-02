/**
 * A work's recipe, as the website reads it from `collection/recipes/<room>/<work>.json`: the
 * engine's dream settings, written in camelCase. It mirrors `DreamSettings`
 * (`engine/src/hypnagogia_engine/dreaming/settings.py`), limits included, so a recipe the
 * engine would refuse fails the site's build instead of showing settings no one can dream.
 */
import { z } from 'astro/zod';

// The engine's limits, as `settings.py` names them.
const MIN_SIDE = 64;
const MAX_SIDE = 2048;
const MAX_ITERATIONS = 5000;
const MAX_STEP_SIZE = 1;
const MAX_CUTOUTS = 256;
const MAX_CUT_POWER = 10;

const Side = z.number().int().min(MIN_SIDE).max(MAX_SIDE);

export const Recipe = z.strictObject({
  prompts: z.array(z.string()).min(1),
  vqgan: z.string(),
  perceptors: z
    .array(z.string())
    .min(1)
    .refine((ids) => new Set(ids).size === ids.length, {
      error: 'Each CLIP model can judge a dream only once.',
    }),
  width: Side,
  height: Side,
  iterations: z.number().int().min(1).max(MAX_ITERATIONS),
  stepSize: z.number().positive().max(MAX_STEP_SIZE),
  cutouts: z.number().int().min(1).max(MAX_CUTOUTS),
  cutPower: z.number().positive().max(MAX_CUT_POWER),
  // A work keeps the seed it was dreamed with. The engine takes seeds up to 2**64 - 1, but
  // JavaScript reads JSON numbers past 2**53 - 1 inexactly, so the site takes only those it
  // can show and dream again digit for digit.
  seed: z.number().int().nonnegative().max(Number.MAX_SAFE_INTEGER),
  // Every work in the collection starts from noise: there are no starting images to publish.
  initImage: z.null(),
  initWeight: z.number().nonnegative(),
});

export type Recipe = z.infer<typeof Recipe>;

/**
 * The models a dream can use, read from the engine's catalog, the single list of them.
 * The site checks the parts it shows, so a change to the catalog fails the build instead
 * of a page.
 */
import { z } from 'astro/zod';

import catalog from '$engine/catalog.json';

const Vqgan = z.object({
  id: z.string(),
  name: z.string(),
  trainedOn: z.string(),
  codes: z.number().int().positive(),
  pieceSize: z.number().int().positive(),
});

const Perceptor = z.object({
  id: z.string(),
  name: z.string(),
  // "2021-07": the month OpenAI published the model.
  released: z.string().regex(/^\d{4}-\d{2}$/),
  // The side, in pixels, of the square images it judges: the smallest cutout.
  inputSize: z.number().int().positive(),
});

const Catalog = z.object({
  vqgans: z.array(Vqgan),
  perceptors: z.array(Perceptor),
});

export type Vqgan = z.infer<typeof Vqgan>;
export type Perceptor = z.infer<typeof Perceptor>;

export const { vqgans, perceptors } = Catalog.parse(catalog);

function named<T extends { id: string }>(entries: readonly T[], kind: string, id: string): T {
  const entry = entries.find((candidate) => candidate.id === id);
  if (!entry) {
    throw new Error(`The catalog has no ${kind} called ${id}.`);
  }
  return entry;
}

export const vqgan = (id: string): Vqgan => named(vqgans, 'VQGAN', id);
export const perceptor = (id: string): Perceptor => named(perceptors, 'CLIP model', id);

/** The critic of a work judged by a single CLIP, as the comparison and the demos are. */
export function soleCritic(ids: readonly string[]): Perceptor {
  const [id] = ids;
  if (id === undefined || ids.length > 1) {
    throw new Error(`Expected a single critic, not ${ids.join(' + ')}.`);
  }
  return perceptor(id);
}

/** "July 2021" */
export function releaseMonth(model: Perceptor): string {
  const [year = '', month = ''] = model.released.split('-');
  return new Date(Number(year), Number(month) - 1).toLocaleDateString('en', {
    month: 'long',
    year: 'numeric',
  });
}

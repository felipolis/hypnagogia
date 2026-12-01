/**
 * The collection, as the website reads it: the rooms from `collection/rooms.json`, and one
 * work per recipe in `collection/recipes/<room>/<work>.json`. Recipes are the engine's
 * dream settings, written in camelCase, so this schema mirrors `DreamSettings`.
 */
import { defineCollection } from 'astro:content';
import { file, glob } from 'astro/loaders';
import { z } from 'astro/zod';

const COLLECTION = '../../collection';
const RECIPE_EXTENSION = '.json';

const rooms = defineCollection({
  loader: file(`${COLLECTION}/rooms.json`),
  schema: z.object({
    name: z.string(),
    description: z.string(),
  }),
});

const works = defineCollection({
  loader: glob({
    pattern: '**/*.json',
    base: `${COLLECTION}/recipes`,
    // "strange-creatures/a-cat-made-of-clouds": the room and the work, as on disk.
    generateId: ({ entry }) => entry.slice(0, -RECIPE_EXTENSION.length),
  }),
  schema: z.object({
    prompts: z.array(z.string()).min(1),
    vqgan: z.string(),
    perceptors: z.array(z.string()).min(1),
    width: z.number().int().positive(),
    height: z.number().int().positive(),
    iterations: z.number().int().positive(),
    stepSize: z.number().positive(),
    cutouts: z.number().int().positive(),
    cutPower: z.number().positive(),
    seed: z.number().int().nonnegative(),
    initImage: z.null(),
    initWeight: z.number().nonnegative(),
  }),
});

export const collections = { rooms, works };

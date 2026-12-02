/**
 * The collection, as the website reads it: the rooms from `collection/rooms.json`, and one
 * work per recipe in `collection/recipes/<room>/<work>.json`, read as `collection/recipe.ts`
 * describes it.
 */
import { defineCollection } from 'astro:content';
import { file, glob } from 'astro/loaders';
import { z } from 'astro/zod';

import { Recipe } from './collection/recipe';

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
  schema: Recipe,
});

export const collections = { rooms, works };

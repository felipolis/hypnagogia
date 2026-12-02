/** How the dreams view names a saved dream, and counts them. */
import { textOf } from '$features/atelier/recipe';
import type { SavedDream } from '$lib/ipc';

/**
 * A dream's prompts. One saved without any, as the engine allowed before it required a prompt,
 * goes by its folder's name, which begins with when it was dreamed.
 */
export function dreamTitle(saved: SavedDream): string {
  const text = textOf(saved.recipe.settings.prompts);
  return text.length > 0 ? text : saved.id;
}

/** "1 dream", "12 dreams, newest first". */
export function dreamCount(count: number): string {
  return count === 1 ? '1 dream' : `${String(count)} dreams, newest first`;
}

/** The start of a dream's folder name: when it began, as the Atelier names it. */
const BEGAN = /^\d{4}-\d{2}-\d{2} \d{2}\.\d{2}\.\d{2}/;

/** When a dream began, read from its folder's name; null for a folder named otherwise. */
export function dreamedAt(saved: SavedDream): Date | null {
  const stamp = BEGAN.exec(saved.id)?.[0];
  if (stamp === undefined) {
    return null;
  }
  // "2026-12-01T21:33:10", without an offset, is the computer's own time, as it was named in.
  return new Date(stamp.replace(' ', 'T').replaceAll('.', ':'));
}

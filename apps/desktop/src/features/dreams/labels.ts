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

/**
 * Picking works by id, and the ones the site shows before a visitor picks any: the dreams the
 * home page types out, which also tint the haze behind pages that have no works of their own.
 */
import { getRooms, type Work } from './gallery';

export const FEATURED = [
  'strange-creatures/an-owl-with-galaxies-for-eyes',
  'strange-creatures/a-whale-swimming-through-a-nebula',
  'impossible-architecture/a-cathedral-made-of-coral',
  'melting-horizons/an-island-floating-on-a-sea-of-clouds',
] as const;

/** The works with these ids, in this order. A missing one fails the build, not a page. */
export async function getWorks(ids: readonly string[]): Promise<Work[]> {
  const works = (await getRooms()).flatMap((room) => room.works);
  return ids.map((id) => {
    const work = works.find((candidate) => candidate.id === id);
    if (!work) {
      throw new Error(`The site shows the work ${id}, which is not in the gallery.`);
    }
    return work;
  });
}

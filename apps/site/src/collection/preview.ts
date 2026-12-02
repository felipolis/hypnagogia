/**
 * A work's picture for link previews. The gallery serves WebP, which not every site that shows
 * previews reads, so the preview is a JPEG made from it when the site is built.
 */
import { getImage } from 'astro:assets';

import type { Work } from './gallery';

// Imported as images, not URLs, so Astro can convert them.
const pictures = import.meta.glob<{ default: ImageMetadata }>('$collection/media/**/*.webp', {
  eager: true,
});

/** The share previews' format, which every site that shows previews reads. */
const PREVIEW_FORMAT = 'jpg';

export interface Preview {
  url: string;
  width: number;
  height: number;
}

export async function previewOf(work: Work): Promise<Preview> {
  const suffix = `/collection/media/${work.id}.webp`;
  const found = Object.entries(pictures).find(([path]) => path.endsWith(suffix));
  if (!found) {
    throw new Error(`The work ${work.id} has no published picture.`);
  }
  const picture = await getImage({ src: found[1].default, format: PREVIEW_FORMAT });
  return {
    url: picture.src,
    width: found[1].default.width,
    height: found[1].default.height,
  };
}

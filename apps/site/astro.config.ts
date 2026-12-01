import { fileURLToPath } from 'node:url';

import { defineConfig } from 'astro/config';

function fromRoot(path: string): string {
  return fileURLToPath(new URL(path, import.meta.url));
}

export default defineConfig({
  // Where the site is served (Cloudflare Workers), for its absolute links.
  site: 'https://hypnagogia.felipolis.workers.dev',
  output: 'static',
  // The site is mostly prose wrapped across lines. Astro 7's default JSX whitespace rules drop
  // the space where a line ends next to an element ("its<em>codebook</em>"); lossless
  // compression keeps it.
  compressHTML: true,
  vite: {
    resolve: {
      alias: {
        // What the site shows but does not own: the app icon, the collection's recipes and
        // media, and the engine's catalog of models.
        $brand: fromRoot('../../brand'),
        $collection: fromRoot('../../collection'),
        $engine: fromRoot('../../engine/src/hypnagogia_engine'),
      },
    },
  },
});

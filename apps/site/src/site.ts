/** What the whole site says about itself, in one place. */

export const NAME = 'Hypnagogia';
export const TAGLINE = 'Dreams from a few words';
export const DESCRIPTION =
  'A gallery of VQGAN+CLIP dreams, the text-to-image technique of 2021, made exactly as it was then, and an atelier to dream your own.';

export const REPOSITORY = 'https://github.com/felipolis/hypnagogia';
export const COLAB_ATELIER =
  'https://colab.research.google.com/github/felipolis/hypnagogia/blob/main/engine/notebooks/atelier.ipynb';

/** The pages, in the order the navigation lists them. */
export const PAGES = [
  { href: '/gallery/', label: 'Gallery' },
  { href: '/how-it-works/', label: 'How it works' },
  { href: '/history/', label: 'History' },
  { href: '/atelier/', label: 'Atelier' },
] as const;

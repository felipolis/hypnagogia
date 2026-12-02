/** What the whole site says about itself, in one place. */

export const NAME = 'Hypnagogia';
export const TAGLINE = 'Dreams from a few words';
export const DESCRIPTION =
  'A gallery of VQGAN+CLIP dreams, the text-to-image technique of 2021, made exactly as it was then, and an atelier to dream your own.';
/**
 * The colour browsers give their own bars: the design system's `--color-night`, written out
 * because a meta tag cannot read a CSS variable. `site.test.ts` keeps the two equal.
 */
export const THEME_COLOR = '#140d12';

/** The repository, as GitHub names it. */
const REPOSITORY_PATH = 'felipolis/hypnagogia';
export const REPOSITORY = `https://github.com/${REPOSITORY_PATH}`;
/** The Atelier's latest release: its page, and the API the download buttons read. */
export const LATEST_RELEASE_URL = `${REPOSITORY}/releases/latest`;
export const LATEST_RELEASE_API = `https://api.github.com/repos/${REPOSITORY_PATH}/releases/latest`;
export const COLAB_ATELIER =
  'https://colab.research.google.com/github/felipolis/hypnagogia/blob/main/engine/notebooks/atelier.ipynb';
/** The Atelier page's section that lists every system and its installers. */
export const DOWNLOADS_ID = 'downloads';
export const DOWNLOADS_URL = `/atelier/#${DOWNLOADS_ID}`;

/** The pages, in the order the navigation lists them. */
export const PAGES = [
  { href: '/gallery/', label: 'Gallery' },
  { href: '/how-it-works/', label: 'How it works' },
  { href: '/history/', label: 'History' },
  { href: '/atelier/', label: 'Atelier' },
] as const;

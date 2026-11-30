/**
 * Turning what the user chose into the engine's recipe: the prompt they
 * wrote, the shape they picked and, in the lab, every setting of 2021.
 */
import { defaults } from '$lib/catalog';
import type { DreamSettings, Guide } from '$lib/engine';

/** Several prompts are separated like in the 2021 notebooks: `a forest | fog:-0.5`. */
const PROMPT_SEPARATOR = '|';

export type Format = 'widescreen' | 'square' | 'portrait';

export interface Shape {
  width: number;
  height: number;
}

/**
 * The shapes on offer. Widescreen and portrait are the collection's (Text2Art showed its
 * gallery in widescreen) and fit an 8 GB graphics card; square is the engine's default size.
 */
export function shape(format: Format, guide: Guide): Shape {
  const side = guide.side.default;
  switch (format) {
    case 'widescreen':
      return WIDESCREEN;
    case 'portrait':
      return { width: WIDESCREEN.height, height: WIDESCREEN.width };
    case 'square':
      return { width: side, height: side };
  }
}

const WIDESCREEN: Shape = { width: 512, height: 288 };

/** The shape on offer closest to a saved dream's. */
export function formatOf({ width, height }: Shape): Format {
  if (width > height) {
    return 'widescreen';
  }
  return width < height ? 'portrait' : 'square';
}

/** Every setting the lab lets the user change. */
export interface Lab {
  vqgan: string;
  perceptor: string;
  iterations: number;
  stepSize: number;
  cutouts: number;
  cutPower: number;
  /** Null for a new random seed every time. */
  seed: number | null;
  initImage: string | null;
  initWeight: number;
}

/** The lab as the engine would set it by itself. */
export function defaultLab(guide: Guide): Lab {
  return {
    vqgan: defaults.vqgan,
    perceptor: defaults.perceptor,
    iterations: guide.iterations.default,
    stepSize: guide.stepSize,
    cutouts: guide.cutouts.default,
    cutPower: guide.cutPower,
    seed: null,
    initImage: null,
    initWeight: 0,
  };
}

/** The prompts in what the user wrote, each still in the prompt syntax. */
export function promptsOf(text: string): string[] {
  return text
    .split(PROMPT_SEPARATOR)
    .map((part) => part.trim())
    .filter((part) => part.length > 0);
}

/** The engine's recipe for a dream. */
export function recipe(text: string, size: Shape, lab: Lab): DreamSettings {
  return {
    prompts: promptsOf(text),
    vqgan: lab.vqgan,
    perceptor: lab.perceptor,
    width: size.width,
    height: size.height,
    iterations: lab.iterations,
    stepSize: lab.stepSize,
    cutouts: lab.cutouts,
    cutPower: lab.cutPower,
    seed: lab.seed,
    initImage: lab.initImage,
    initWeight: lab.initImage === null ? 0 : lab.initWeight,
  };
}

/** The lab and prompt that dream a saved recipe again, seed and all. */
export function fromRecipe(settings: DreamSettings): { text: string; lab: Lab } {
  return {
    text: settings.prompts.join(` ${PROMPT_SEPARATOR} `),
    lab: {
      vqgan: settings.vqgan,
      perceptor: settings.perceptor,
      iterations: settings.iterations,
      stepSize: settings.stepSize,
      cutouts: settings.cutouts,
      cutPower: settings.cutPower,
      seed: settings.seed,
      initImage: settings.initImage,
      initWeight: settings.initWeight,
    },
  };
}

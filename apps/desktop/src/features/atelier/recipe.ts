/**
 * Turning what the user chose into the engine's recipe: the prompt they
 * wrote, the shape and quality they picked and, in the lab, every setting of 2021.
 */
import { defaults } from '$lib/catalog';
import type { Device, DreamSettings, Guide, Quality, QualityPreset } from '$lib/engine';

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
  /** The CLIP models that judge together. */
  perceptors: string[];
  iterations: number;
  stepSize: number;
  cutouts: number;
  cutPower: number;
  /** Null for a new random seed every time. */
  seed: number | null;
  initImage: string | null;
  initWeight: number;
}

/** The lab a new dream starts from: the 2021 defaults, at the quality the device can take. */
export function defaultLab(guide: Guide, device: Device | null): Lab {
  return withQuality(
    {
      vqgan: defaults.vqgan,
      perceptors: [],
      iterations: guide.iterations.default,
      stepSize: guide.stepSize,
      cutouts: guide.cutouts.default,
      cutPower: guide.cutPower,
      seed: null,
      initImage: null,
      initWeight: 0,
    },
    guide.qualities[startingQuality(guide, device)],
  );
}

/**
 * The finest quality the graphics card has the memory for. Where its memory is unknown (a
 * Mac's GPU shares the computer's, and the processor has no limit worth a slower dream) or
 * too small for any, the quickest.
 */
export function startingQuality(guide: Guide, device: Device | null): Quality {
  const qualities = qualitiesOf(guide);
  const [quickest] = qualities;
  if (quickest === undefined) {
    throw new Error('The engine offers no quality.');
  }
  const memory = device?.memoryBytes ?? null;
  if (memory === null) {
    return quickest;
  }
  return qualities.findLast((quality) => fits(guide.qualities[quality], device)) ?? quickest;
}

/** Whether the device has the memory a quality needs; unknown memory is taken to fit. */
export function fits(preset: QualityPreset, device: Device | null): boolean {
  const memory = device?.memoryBytes ?? null;
  return memory === null || preset.memoryBytes <= memory;
}

/** The lab with a quality's critics, iterations and cutouts; everything else stays. */
export function withQuality(lab: Lab, preset: QualityPreset): Lab {
  return {
    ...lab,
    perceptors: [...preset.perceptors],
    iterations: preset.iterations,
    cutouts: preset.cutouts,
  };
}

/** The quality the lab is set to, or null once the lab has been changed by hand. */
export function qualityOf(lab: Lab, guide: Guide): Quality | null {
  const matches = (preset: QualityPreset): boolean =>
    preset.iterations === lab.iterations &&
    preset.cutouts === lab.cutouts &&
    preset.perceptors.length === lab.perceptors.length &&
    preset.perceptors.every((id) => lab.perceptors.includes(id));
  return qualitiesOf(guide).find((quality) => matches(guide.qualities[quality])) ?? null;
}

/** The qualities on offer, from quickest to finest, as the engine lists them. */
export function qualitiesOf(guide: Guide): Quality[] {
  // The record's keys are exactly its qualities: `Object.keys` only loses that in its type.
  return Object.keys(guide.qualities) as Quality[];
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
    perceptors: [...lab.perceptors],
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
      perceptors: [...settings.perceptors],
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

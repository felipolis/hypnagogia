/**
 * Turning what the user chose into the engine's recipe: the prompt they
 * wrote, the shape and quality they picked and, in the lab, every setting of 2021.
 */
import { defaults } from '$lib/catalog';
import {
  type Bounds,
  type Device,
  type DreamSettings,
  type Guide,
  QUALITIES,
  type Quality,
  type QualityPreset,
} from '$lib/engine';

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

/** A number as typed in one of the lab's fields: null while the field is empty. */
type Typed = number | null;

/**
 * Every setting the lab lets the user change. Its numbers are as typed, so `recipe` checks
 * them against the engine's bounds before a dream is asked for.
 */
export interface Lab {
  vqgan: string;
  /** The CLIP models that judge together. */
  perceptors: string[];
  iterations: Typed;
  stepSize: Typed;
  cutouts: Typed;
  cutPower: Typed;
  /** Whether every dream starts from `seed`, rather than from a new random one. */
  fixedSeed: boolean;
  seed: Typed;
  initImage: string | null;
  initWeight: Typed;
}

/** The lab a new dream starts from: the 2021 settings, at the quality the device can take. */
export function defaultLab(guide: Guide, device: Device | null): Lab {
  return {
    vqgan: defaults.vqgan,
    ...qualitySettings(guide.qualities[startingQuality(guide, device)]),
    stepSize: guide.stepSize,
    cutPower: guide.cutPower,
    fixedSeed: false,
    seed: null,
    initImage: null,
    initWeight: 0,
  };
}

/**
 * The finest quality the graphics card has the memory for. Where its memory is unknown (a
 * Mac's GPU shares the computer's, and the processor has no limit worth a slower dream) or
 * too small for any, the quickest.
 */
export function startingQuality(guide: Guide, device: Device | null): Quality {
  const [quickest] = QUALITIES;
  const memory = device?.memoryBytes ?? null;
  if (memory === null) {
    return quickest;
  }
  return QUALITIES.findLast((quality) => fits(guide.qualities[quality], device)) ?? quickest;
}

/** Whether the device has the memory a quality needs; unknown memory is taken to fit. */
export function fits(preset: QualityPreset, device: Device | null): boolean {
  const memory = device?.memoryBytes ?? null;
  return memory === null || preset.memoryBytes <= memory;
}

/** The lab with a quality's critics, iterations and cutouts; everything else stays. */
export function withQuality(lab: Lab, preset: QualityPreset): Lab {
  return { ...lab, ...qualitySettings(preset) };
}

/** The settings a quality stands for, as the lab holds them. */
function qualitySettings(
  preset: QualityPreset,
): Pick<Lab, 'perceptors' | 'iterations' | 'cutouts'> {
  return {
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
  return QUALITIES.find((quality) => matches(guide.qualities[quality])) ?? null;
}

/** The prompts in what the user wrote, each still in the prompt syntax. */
export function promptsOf(text: string): string[] {
  return text
    .split(PROMPT_SEPARATOR)
    .map((part) => part.trim())
    .filter((part) => part.length > 0);
}

/** The prompts written back as one line, the way the user types them. */
export function textOf(prompts: readonly string[]): string {
  return prompts.join(` ${PROMPT_SEPARATOR} `);
}

/** A field of the lab whose value the engine would refuse. */
export type LabField = 'iterations' | 'stepSize' | 'cutouts' | 'cutPower' | 'seed' | 'initWeight';

/** The engine's recipe for a dream, or why the lab cannot make one and which field to fix. */
export type Recipe =
  { ok: true; settings: DreamSettings } | { ok: false; problem: string; field: LabField };

/**
 * The engine's recipe for a dream, once every number in the lab is within the bounds of the
 * engine's guide: the engine refuses anything else.
 */
export function recipe(text: string, size: Shape, lab: Lab, guide: Guide): Recipe {
  const { iterations, stepSize, cutouts, cutPower, seed, initImage, initWeight } = lab;
  if (!isWholeWithin(iterations, guide.iterations)) {
    return refused(
      'iterations',
      `Iterations must be a whole number from ${spoken(guide.iterations)}.`,
    );
  }
  if (!isAboveZeroUpTo(stepSize, guide.maxStepSize)) {
    return refused(
      'stepSize',
      `Step size must be above 0 and at most ${String(guide.maxStepSize)}.`,
    );
  }
  if (!isWholeWithin(cutouts, guide.cutouts)) {
    return refused('cutouts', `Cutouts must be a whole number from ${spoken(guide.cutouts)}.`);
  }
  if (!isAboveZeroUpTo(cutPower, guide.maxCutPower)) {
    return refused(
      'cutPower',
      `Cut power must be above 0 and at most ${String(guide.maxCutPower)}.`,
    );
  }
  let startingSeed: number | null = null;
  if (lab.fixedSeed) {
    if (!isSeed(seed)) {
      return refused('seed', 'The seed must be a whole number, 0 or more.');
    }
    startingSeed = seed;
  }
  // Without a starting image, there is nothing for its weight to keep the dream close to.
  let imageWeight = 0;
  if (initImage !== null) {
    if (!isAtLeastZero(initWeight)) {
      return refused('initWeight', 'The starting image’s weight must be 0 or more.');
    }
    imageWeight = initWeight;
  }
  return {
    ok: true,
    settings: {
      prompts: promptsOf(text),
      vqgan: lab.vqgan,
      perceptors: [...lab.perceptors],
      width: size.width,
      height: size.height,
      iterations,
      stepSize,
      cutouts,
      cutPower,
      seed: startingSeed,
      initImage,
      initWeight: imageWeight,
    },
  };
}

function refused(field: LabField, problem: string): Recipe {
  return { ok: false, problem, field };
}

function isWholeWithin(value: Typed, bounds: Bounds): value is number {
  return (
    value !== null && Number.isInteger(value) && value >= bounds.minimum && value <= bounds.maximum
  );
}

/** Above zero (which an input's inclusive `min` cannot say) and at most `maximum`. */
function isAboveZeroUpTo(value: Typed, maximum: number): value is number {
  return value !== null && value > 0 && value <= maximum;
}

function isAtLeastZero(value: Typed): value is number {
  return value !== null && Number.isFinite(value) && value >= 0;
}

/** A seed JavaScript holds exactly, so the engine gets the very number the user typed. */
function isSeed(value: Typed): value is number {
  return value !== null && Number.isSafeInteger(value) && value >= 0;
}

/** "1 to 5000" */
function spoken(bounds: Bounds): string {
  return `${String(bounds.minimum)} to ${String(bounds.maximum)}`;
}

/** The lab and prompt that dream a saved recipe again, seed and all. */
export function fromRecipe(settings: DreamSettings): { text: string; lab: Lab } {
  return {
    text: textOf(settings.prompts),
    lab: {
      vqgan: settings.vqgan,
      perceptors: [...settings.perceptors],
      iterations: settings.iterations,
      stepSize: settings.stepSize,
      cutouts: settings.cutouts,
      cutPower: settings.cutPower,
      fixedSeed: settings.seed !== null,
      seed: settings.seed,
      initImage: settings.initImage,
      initWeight: settings.initWeight,
    },
  };
}

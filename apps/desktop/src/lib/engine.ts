/**
 * What the engine says, exactly as it says it: the events of
 * `hypnagogia_engine.service.messages`, which the Atelier passes on untouched, and the
 * recipes it saves.
 */

export interface Device {
  kind: 'cuda' | 'mps' | 'cpu';
  name: string;
  /** Unknown where the GPU shares the machine's memory, and on the CPU. */
  memoryBytes: number | null;
}

export interface Bounds {
  minimum: number;
  maximum: number;
  default: number;
}

/**
 * Text2Art's qualities, from quickest to finest. The guide's `qualities` cannot carry this
 * order: engine events reach the interface through serde_json, which sorts an object's keys.
 */
export const QUALITIES = ['sketch', 'normal', 'fine'] as const;

export type Quality = (typeof QUALITIES)[number];

/** The critics, iterations and cutouts a quality stands for, and the GPU memory it needs. */
export interface QualityPreset {
  perceptors: string[];
  iterations: number;
  cutouts: number;
  memoryBytes: number;
}

/** What a dream's settings default to and may range over. */
export interface Guide {
  side: Bounds;
  iterations: Bounds;
  cutouts: Bounds;
  stepSize: number;
  maxStepSize: number;
  cutPower: number;
  maxCutPower: number;
  qualities: Record<Quality, QualityPreset>;
}

/** A dream's recipe, as the engine reads it (`DreamSettings`). */
export interface DreamSettings {
  /** Each in the prompt syntax: `fog:-0.5`. */
  prompts: string[];
  vqgan: string;
  /** The CLIP models that judge together. */
  perceptors: string[];
  width: number;
  height: number;
  iterations: number;
  stepSize: number;
  cutouts: number;
  cutPower: number;
  /** Null picks a random seed; the dream reports the one it used. */
  seed: number | null;
  initImage: string | null;
  initWeight: number;
}

/** Settings as version 0.1 saved them, before critics could judge together. */
interface SingleCriticSettings extends Omit<DreamSettings, 'perceptors'> {
  perceptor: string;
}

/** Settings read from a saved recipe, whichever version of the engine saved it. */
export type SavedSettings = DreamSettings | SingleCriticSettings;

/** A saved recipe's settings, in the shape the engine reads today. */
export function currentSettings(saved: SavedSettings): DreamSettings {
  if ('perceptors' in saved) {
    return saved;
  }
  const { perceptor, ...settings } = saved;
  return { ...settings, perceptors: [perceptor] };
}

export type FailureReason = 'memory' | 'request' | 'error';

export type EngineEvent =
  | { type: 'ready'; device: Device; guide: Guide }
  | { type: 'download'; id: string; doneBytes: number; totalBytes: number }
  | { type: 'started'; id: string; seed: number; width: number; height: number; iterations: number }
  | { type: 'step'; id: string; iteration: number; loss: number; preview: string }
  | { type: 'done'; id: string; image: string; video: string; recipe: string }
  | { type: 'cancelled'; id: string }
  | { type: 'failed'; id: string | null; reason: FailureReason; message: string };

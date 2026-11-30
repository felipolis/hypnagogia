/**
 * What the engine says, exactly as it says it: the events of
 * `hypnagogia_engine.service.messages`, which the Atelier passes on untouched.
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

/** What a dream's settings default to and may range over. */
export interface Guide {
  side: Bounds;
  iterations: Bounds;
  cutouts: Bounds;
  stepSize: number;
  cutPower: number;
  maxCutPower: number;
}

/** A dream's recipe, as the engine reads it (`DreamSettings`). */
export interface DreamSettings {
  /** Each in the prompt syntax: `fog:-0.5`. */
  prompts: string[];
  vqgan: string;
  perceptor: string;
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

export type FailureReason = 'memory' | 'request' | 'error';

export type EngineEvent =
  | { type: 'ready'; device: Device; guide: Guide }
  | { type: 'download'; id: string; doneBytes: number; totalBytes: number }
  | { type: 'started'; id: string; seed: number; width: number; height: number; iterations: number }
  | { type: 'step'; id: string; iteration: number; loss: number; preview: string }
  | { type: 'done'; id: string; image: string; video: string; recipe: string }
  | { type: 'cancelled'; id: string }
  | { type: 'failed'; id: string | null; reason: FailureReason; message: string };

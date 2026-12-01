/**
 * The atelier's state: the engine, the dream under way, and what the user has
 * chosen so far. One instance lives as long as the window, so switching to
 * another view and back keeps the prompt, the lab and the dream.
 */
import type { Device, EngineEvent, Guide } from '$lib/engine';
import * as ipc from '$lib/ipc';

import { defaultLab, type Format, type Lab, recipe, shape } from './recipe';

export type EngineState = 'waking' | 'ready' | 'stopped';

export interface Download {
  doneBytes: number;
  totalBytes: number;
}

/** The dream the atelier is showing: under way, just finished, or just failed. */
export interface Current {
  id: string;
  prompt: string;
  phase: 'waiting' | 'dreaming' | 'cancelling' | 'done' | 'failed';
  download: Download | null;
  iteration: number;
  iterations: number;
  width: number;
  height: number;
  seed: number | null;
  /** The latest step's image, as a data URL. */
  preview: string | null;
  /** Where the dream is saved, and its image once it is finished. */
  folder: string;
  image: string | null;
  failure: string | null;
}

const MEMORY_ADVICE =
  'This dream needs more memory than the graphics card has. A lower quality, a smaller shape or fewer critics may fit.';

export class Studio {
  engine: EngineState = $state('waking');
  device: Device | null = $state(null);
  guide: Guide | null = $state(null);
  text = $state('');
  format: Format = $state('widescreen');
  lab: Lab | null = $state(null);
  labOpen = $state(false);
  current: Current | null = $state(null);

  get dreaming(): boolean {
    const phase = this.current?.phase;
    return phase === 'waiting' || phase === 'dreaming' || phase === 'cancelling';
  }

  /** Starts the engine and follows what it says; returns a function that stops listening. */
  async wake(): Promise<() => void> {
    const stopEvents = await ipc.onEngine((event) => {
      this.#receive(event);
    });
    const stopStopped = await ipc.onEngineStopped(() => {
      this.engine = 'stopped';
      if (this.dreaming && this.current) {
        this.current = { ...this.current, phase: 'failed', failure: 'The engine stopped.' };
      }
    });
    await this.restart();
    return () => {
      stopEvents();
      stopStopped();
    };
  }

  async restart(): Promise<void> {
    this.engine = 'waking';
    await ipc.startEngine();
  }

  async dream(): Promise<void> {
    if (!this.guide || !this.lab || this.dreaming) {
      return;
    }
    const prompt = this.text.trim();
    const settings = recipe(prompt, shape(this.format, this.guide), this.lab);
    const ticket = await ipc.dream(prompt, settings);
    this.current = {
      id: ticket.id,
      prompt,
      phase: 'waiting',
      download: null,
      iteration: 0,
      iterations: settings.iterations,
      width: settings.width,
      height: settings.height,
      seed: settings.seed,
      preview: null,
      folder: ticket.folder,
      image: null,
      failure: null,
    };
  }

  async cancel(): Promise<void> {
    if (!this.current || !this.dreaming) {
      return;
    }
    this.current = { ...this.current, phase: 'cancelling' };
    await ipc.cancelDream(this.current.id);
  }

  #receive(event: EngineEvent): void {
    if (event.type === 'ready') {
      this.engine = 'ready';
      this.device = event.device;
      this.guide = event.guide;
      this.lab ??= defaultLab(event.guide, event.device);
      return;
    }
    const current = this.current;
    if (current?.id !== event.id) {
      return;
    }
    switch (event.type) {
      case 'download':
        this.current = {
          ...current,
          download: { doneBytes: event.doneBytes, totalBytes: event.totalBytes },
        };
        break;
      case 'started':
        this.current = {
          ...current,
          phase: current.phase === 'cancelling' ? 'cancelling' : 'dreaming',
          download: null,
          iterations: event.iterations,
          width: event.width,
          height: event.height,
          seed: event.seed,
        };
        break;
      case 'step':
        this.current = { ...current, iteration: event.iteration + 1, preview: event.preview };
        break;
      case 'done':
        this.current = { ...current, phase: 'done', image: event.image };
        break;
      case 'cancelled':
        this.current = null;
        break;
      case 'failed':
        this.current = {
          ...current,
          phase: 'failed',
          failure: event.reason === 'memory' ? MEMORY_ADVICE : event.message,
        };
        break;
    }
  }
}

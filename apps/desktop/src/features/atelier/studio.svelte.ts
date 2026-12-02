/**
 * The atelier's state: the engine, the dream under way, and what the user has
 * chosen so far. One instance lives as long as the window, so switching to
 * another view and back keeps the prompt, the lab and the dream.
 */
import type { Device, EngineEvent, Guide } from '$lib/engine';
import * as ipc from '$lib/ipc';

import { defaultLab, type Format, type Lab, promptsOf, type Recipe, recipe, shape } from './recipe';

export type EngineState = 'waking' | 'ready' | 'stopped';

export interface Download {
  doneBytes: number;
  totalBytes: number;
}

/** What the engine says about one dream. */
type DreamEvent = Exclude<EngineEvent, { type: 'ready' }>;

/** The dream the atelier is showing: being asked for, under way, just finished, or just failed. */
export interface Current {
  /**
   * The id the dream's events carry and the folder it is saved in. Null while the dream is
   * being asked for: the engine hears of it before the Atelier answers with its ticket.
   */
  ticket: ipc.Ticket | null;
  prompt: string;
  phase: 'requesting' | 'waiting' | 'dreaming' | 'cancelling' | 'done' | 'failed';
  download: Download | null;
  iteration: number;
  iterations: number;
  width: number;
  height: number;
  seed: number | null;
  /** The latest step's image, as a data URL. */
  preview: string | null;
  /** The finished dream's image. */
  image: string | null;
  failure: string | null;
}

const MEMORY_ADVICE =
  'This dream needs more memory than the graphics card has. A lower quality, a smaller shape or fewer critics may fit.';

export class Studio {
  engine: EngineState = $state('waking');
  /** Why the engine could not be started, until it is asked to start again. */
  startFailure: string | null = $state(null);
  device: Device | null = $state(null);
  guide: Guide | null = $state(null);
  text = $state('');
  format: Format = $state('widescreen');
  lab: Lab | null = $state(null);
  labOpen = $state(false);
  current: Current | null = $state(null);
  /** How many dreams were finished since the window opened: a list of them reloads as it grows. */
  finished = $state(0);
  /** Events that arrived while the dream they may be about was still being asked for. */
  #early: DreamEvent[] = [];

  get dreaming(): boolean {
    const phase = this.current?.phase;
    return (
      phase === 'requesting' ||
      phase === 'waiting' ||
      phase === 'dreaming' ||
      phase === 'cancelling'
    );
  }

  /** The recipe the atelier is set to, or why the lab cannot make one; null before the engine is. */
  get request(): Recipe | null {
    if (!this.guide || !this.lab) {
      return null;
    }
    return recipe(this.text, shape(this.format, this.guide), this.lab, this.guide);
  }

  /** Whether a dream can be asked for: the engine is free, a prompt is written, the lab holds. */
  get canDream(): boolean {
    return (
      this.engine === 'ready' &&
      !this.dreaming &&
      promptsOf(this.text).length > 0 &&
      this.request?.ok === true
    );
  }

  /** Starts the engine and follows what it says; returns a function that stops listening. */
  async wake(): Promise<() => void> {
    const stopEvents = await ipc.onEngine((event) => {
      this.#receive(event);
    });
    let stopStopped: () => void;
    try {
      stopStopped = await ipc.onEngineStopped(() => {
        this.engine = 'stopped';
        if (this.dreaming) {
          this.#fail('The engine stopped.');
        }
      });
    } catch (error: unknown) {
      stopEvents();
      throw error;
    }
    await this.restart();
    return () => {
      stopEvents();
      stopStopped();
    };
  }

  /** Starts the engine; when it cannot start, `startFailure` says why. */
  async restart(): Promise<void> {
    this.engine = 'waking';
    this.startFailure = null;
    try {
      await ipc.startEngine();
    } catch (error: unknown) {
      this.engine = 'stopped';
      this.startFailure = String(error);
    }
  }

  /** Asks the engine for the dream the atelier is set to; a failure shows on the stage. */
  async dream(): Promise<void> {
    const request = this.request;
    if (!this.canDream || request?.ok !== true) {
      return;
    }
    const { settings } = request;
    const prompt = this.text.trim();
    // Shown, and counted as dreaming, at once: a second Dream must not ask for another.
    this.current = {
      ticket: null,
      prompt,
      phase: 'requesting',
      download: null,
      iteration: 0,
      iterations: settings.iterations,
      width: settings.width,
      height: settings.height,
      seed: settings.seed,
      preview: null,
      image: null,
      failure: null,
    };
    let ticket: ipc.Ticket;
    try {
      ticket = await ipc.dream(prompt, settings);
    } catch (error: unknown) {
      this.#early = [];
      this.#fail(`Could not ask the engine for the dream: ${String(error)}`);
      return;
    }
    const early = this.#early;
    this.#early = [];
    // The engine may have stopped while the dream was being asked for.
    if (this.current.phase !== 'requesting') {
      return;
    }
    this.current = { ...this.current, ticket, phase: 'waiting' };
    for (const event of early) {
      this.#follow(event);
    }
  }

  /**
   * Asks the engine to stop the dream. The engine only fails to hear it when it is no longer
   * running, so that ends the dream on the stage.
   */
  async cancel(): Promise<void> {
    const current = this.current;
    if (!current?.ticket || (current.phase !== 'waiting' && current.phase !== 'dreaming')) {
      return;
    }
    this.current = { ...current, phase: 'cancelling' };
    try {
      await ipc.cancelDream(current.ticket.id);
    } catch (error: unknown) {
      this.#fail(`Could not stop the dream: ${String(error)}`);
    }
  }

  #receive(event: EngineEvent): void {
    if (event.type === 'ready') {
      this.engine = 'ready';
      this.startFailure = null;
      this.device = event.device;
      this.guide = event.guide;
      this.lab ??= defaultLab(event.guide, event.device);
      return;
    }
    if (this.current?.phase === 'requesting') {
      this.#early.push(event);
      return;
    }
    this.#follow(event);
  }

  #follow(event: DreamEvent): void {
    const current = this.current;
    if (current?.ticket?.id !== event.id) {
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
        this.finished += 1;
        break;
      case 'cancelled':
        this.current = null;
        break;
      case 'failed':
        this.#fail(event.reason === 'memory' ? MEMORY_ADVICE : event.message);
        break;
    }
  }

  /** Ends the dream on the stage, saying what went wrong. */
  #fail(failure: string): void {
    if (this.current) {
      this.current = { ...this.current, phase: 'failed', failure };
    }
  }
}

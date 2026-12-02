/**
 * The atelier's state: the engine, the dreams of this session and their queue, and what the
 * user has chosen so far. One instance lives as long as the window, so switching to another
 * view and back keeps the prompt, the lab and the dreams.
 *
 * Dream can be pressed while a dream is under way: the new one waits its turn in the engine,
 * which dreams one at a time. The prompt empties for the next one, and the lab stays free.
 */
import type { Device, DreamSettings, EngineEvent, Guide } from '$lib/engine';
import * as ipc from '$lib/ipc';

import { defaultLab, type Format, type Lab, promptsOf, type Recipe, recipe, shape } from './recipe';
import {
  type Dream,
  type DreamEvent,
  dismissed,
  failed,
  follow,
  idOf,
  isPending,
  onStage,
  trashed,
  underWay,
  waiting,
} from './session';

export type EngineState = 'waking' | 'ready' | 'stopped';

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
  /** Every dream asked for since the window opened, oldest first; cancelled ones leave. */
  dreams: Dream[] = $state([]);
  /** The dream the user chose to look at, by key; null to follow the one being dreamed. */
  picked: number | null = $state(null);
  /** How many dreams were finished since the window opened: a list of them reloads as it grows. */
  finished = $state(0);
  /** The key the next dream asked for takes. */
  #nextKey = 0;
  /** Events that arrived while the dream they may be about was still being asked for. */
  #early: DreamEvent[] = [];
  /** The requests sent so far, one after another, so their tickets come back in order. */
  #requests: Promise<void> = Promise.resolve();

  /** The dream on the stage. */
  get current(): Dream | null {
    return onStage(this.dreams, this.picked);
  }

  /** The dream the engine is serving, or will serve next. */
  get underWay(): Dream | null {
    return underWay(this.dreams);
  }

  /** The dreams waiting their turn behind it. */
  get waiting(): Dream[] {
    return waiting(this.dreams);
  }

  /** Whether any dream is being asked for, waits, or is being dreamed. */
  get dreaming(): boolean {
    return this.dreams.some(isPending);
  }

  /** The recipe the atelier is set to, or why the lab cannot make one; null before the engine is. */
  get request(): Recipe | null {
    if (!this.guide || !this.lab) {
      return null;
    }
    return recipe(this.text, shape(this.format, this.guide), this.lab, this.guide);
  }

  /** Whether a dream can be asked for: the engine is ready, a prompt is written, the lab holds. */
  get canDream(): boolean {
    return this.engine === 'ready' && promptsOf(this.text).length > 0 && this.request?.ok === true;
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
        this.#failPending('The engine stopped.');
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

  /**
   * Asks the engine for the dream the atelier is set to, behind any it is already dreaming. It
   * never rejects: a failure shows on the dream itself.
   */
  dream(): Promise<void> {
    const request = this.request;
    if (!this.canDream || request?.ok !== true) {
      return this.#requests;
    }
    // The prompt is free for the next dream; the shape, the quality and the lab stay as set.
    const prompt = this.text.trim();
    this.text = '';
    return this.#enqueue(prompt, request.settings);
  }

  /** Asks again for a dream that failed, with the very settings it was asked with. */
  retry(dream: Dream): Promise<void> {
    if (dream.phase !== 'failed' || this.engine !== 'ready') {
      return this.#requests;
    }
    this.dismiss(dream);
    return this.#enqueue(dream.prompt, dream.settings);
  }

  #enqueue(prompt: string, settings: DreamSettings): Promise<void> {
    const key = this.#nextKey;
    this.#nextKey += 1;
    // Listed at once, and asked for only once the request before it has its ticket.
    this.dreams = [
      ...this.dreams,
      {
        key,
        ticket: null,
        prompt,
        settings,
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
      },
    ];
    // A dream just asked for is what the user wants to watch, whatever they looked at before.
    this.picked = null;
    this.#requests = this.#requests.then(() => this.#ask(key, prompt, settings));
    return this.#requests;
  }

  /** Shows `dream` on the stage until another is picked; null follows the one being dreamed. */
  pick(dream: Dream | null): void {
    this.picked = dream?.key ?? null;
  }

  /** Takes a dream that has ended off the row; it stays among the user's dreams. */
  dismiss(dream: Dream): void {
    this.dreams = dismissed(this.dreams, dream.key);
    if (this.picked === dream.key) {
      this.picked = null;
    }
  }

  /** Takes the ended dream saved in `folder` off the row, once its folder went to the trash. */
  forget(folder: string): void {
    this.dreams = trashed(this.dreams, folder);
    if (!this.dreams.some((dream) => dream.key === this.picked)) {
      this.picked = null;
    }
  }

  /**
   * Asks the engine to let a dream go, whether it waits or is being dreamed. It never rejects:
   * the engine only fails to hear it when it is no longer running, which ends the dream.
   */
  async cancel(dream: Dream): Promise<void> {
    const id = idOf(dream);
    if (id === null || (dream.phase !== 'waiting' && dream.phase !== 'dreaming')) {
      return;
    }
    this.#update(dream.key, (pending) => ({ ...pending, phase: 'cancelling' }));
    try {
      await ipc.cancelDream(id);
      // One that was only waiting never starts, and the engine says so only when its turn
      // comes: it leaves the queue now. (A dream it starts anyway is let go at once.)
      if (dream.phase === 'waiting' && dream.key !== this.underWay?.key) {
        this.dreams = this.dreams.filter((left) => left.key !== dream.key);
      }
    } catch (error: unknown) {
      this.#update(dream.key, (pending) =>
        failed(pending, `Could not stop the dream: ${String(error)}`),
      );
    }
  }

  async #ask(key: number, prompt: string, settings: DreamSettings): Promise<void> {
    let ticket: ipc.Ticket;
    try {
      ticket = await ipc.dream(prompt, settings);
    } catch (error: unknown) {
      this.#early = [];
      this.#update(key, (dream) =>
        failed(dream, `Could not ask the engine for the dream: ${String(error)}`),
      );
      return;
    }
    const early = this.#early;
    this.#early = [];
    // The engine may have stopped while the dream was being asked for.
    if (this.dreams.find((dream) => dream.key === key)?.phase !== 'requesting') {
      return;
    }
    this.#update(key, (dream) => ({ ...dream, ticket, phase: 'waiting' }));
    for (const event of early) {
      this.#follow(event);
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
    if (this.dreams.some((dream) => dream.phase === 'requesting')) {
      this.#early.push(event);
      return;
    }
    this.#follow(event);
  }

  #follow(event: DreamEvent): void {
    const before = this.dreams;
    this.dreams = follow(before, event);
    if (event.type === 'done' && before.some((dream) => idOf(dream) === event.id)) {
      this.finished += 1;
    }
  }

  /** Ends every dream that has not ended, saying why. */
  #failPending(failure: string): void {
    this.dreams = this.dreams.map((dream) => (isPending(dream) ? failed(dream, failure) : dream));
  }

  #update(key: number, change: (dream: Dream) => Dream): void {
    this.dreams = this.dreams.map((dream) => (dream.key === key ? change(dream) : dream));
  }
}

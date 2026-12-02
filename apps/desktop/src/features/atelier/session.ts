/**
 * The dreams asked for while the Atelier is open, in the order the engine serves them: one at
 * a time, the oldest first, while the others wait their turn. Pure functions over that list,
 * so the queue's rules are tested without the engine.
 */
import type { DreamSettings, EngineEvent } from '$lib/engine';
import type { Ticket } from '$lib/ipc';

/** What the engine says about one dream. */
export type DreamEvent = Exclude<EngineEvent, { type: 'ready' }>;

export interface Download {
  doneBytes: number;
  totalBytes: number;
}

export type Phase = 'requesting' | 'waiting' | 'dreaming' | 'cancelling' | 'done' | 'failed';

/** One dream of the session: being asked for, waiting, under way, finished, or failed. */
export interface Dream {
  /** Which dream of the session this is, from the moment it is asked for. */
  key: number;
  /**
   * The id the dream's events carry and the folder it is saved in. Null while the dream is
   * being asked for: the engine hears of it before the Atelier answers with its ticket.
   */
  ticket: Ticket | null;
  prompt: string;
  /** What it was asked with, so a dream that failed can be asked for again. */
  settings: DreamSettings;
  phase: Phase;
  download: Download | null;
  iteration: number;
  iterations: number;
  width: number;
  height: number;
  seed: number | null;
  /** The latest step's image, as a data URL, until the finished image replaces it. */
  preview: string | null;
  /** The finished dream's image. */
  image: string | null;
  failure: string | null;
}

export const MEMORY_ADVICE =
  'This dream needs more memory than the graphics card has. A lower quality, a smaller shape or fewer critics may fit.';

/** Whether a dream has not ended: it is being asked for, waits, or is being dreamed. */
export function isPending(dream: Dream): boolean {
  return dream.phase !== 'done' && dream.phase !== 'failed';
}

/** The dream being served, or next to be: the oldest that has not ended. */
export function underWay(dreams: readonly Dream[]): Dream | null {
  return dreams.find(isPending) ?? null;
}

/** The dreams waiting behind the one under way, in the order they will be dreamed. */
export function waiting(dreams: readonly Dream[]): Dream[] {
  return dreams.filter(isPending).slice(1);
}

/**
 * The dream the stage shows: the one picked, while it is in the session; otherwise the one
 * being dreamed; otherwise the latest that ended. One merely waiting for its models keeps the
 * stage on the dream that ended before it, so a finished image stays in view until the next
 * one starts forming.
 */
export function onStage(dreams: readonly Dream[], picked: number | null): Dream | null {
  const chosen = dreams.find((dream) => dream.key === picked);
  if (chosen) {
    return chosen;
  }
  const current = underWay(dreams);
  if (current && current.phase !== 'requesting' && current.phase !== 'waiting') {
    return current;
  }
  return dreams.findLast((dream) => !isPending(dream)) ?? current;
}

export function idOf(dream: Dream): string | null {
  return dream.ticket?.id ?? null;
}

/** The session once `event` is applied to the dream it is about; unchanged for any other. */
export function follow(dreams: readonly Dream[], event: DreamEvent): Dream[] {
  // A request the engine could not read names no dream.
  if (event.id === null) {
    return [...dreams];
  }
  if (event.type === 'cancelled') {
    return dreams.filter((dream) => idOf(dream) !== event.id);
  }
  return dreams.map((dream) =>
    idOf(dream) === event.id && isPending(dream) ? apply(dream, event) : dream,
  );
}

function apply(dream: Dream, event: Exclude<DreamEvent, { type: 'cancelled' }>): Dream {
  switch (event.type) {
    case 'download':
      return { ...dream, download: { doneBytes: event.doneBytes, totalBytes: event.totalBytes } };
    case 'started':
      return {
        ...dream,
        phase: dream.phase === 'cancelling' ? 'cancelling' : 'dreaming',
        download: null,
        iterations: event.iterations,
        width: event.width,
        height: event.height,
        seed: event.seed,
      };
    case 'step':
      return { ...dream, iteration: event.iteration + 1, preview: event.preview };
    case 'done':
      // The finished image is on disk: the last preview's data no longer needs keeping.
      return { ...dream, phase: 'done', image: event.image, preview: null };
    case 'failed':
      return failed(dream, event.reason === 'memory' ? MEMORY_ADVICE : event.message);
  }
}

/**
 * The session without a dream that has ended: it leaves the row, and stays saved in the dreams
 * folder. A dream still asked for, waiting or forming stays: only Stop lets it go.
 */
export function dismissed(dreams: readonly Dream[], key: number): Dream[] {
  return dreams.filter((dream) => dream.key !== key || isPending(dream));
}

/**
 * The session without the ended dream saved in `folder`, once that folder went to the trash:
 * nothing of it is left to show.
 */
export function trashed(dreams: readonly Dream[], folder: string): Dream[] {
  return dreams.filter((dream) => dream.ticket?.folder !== folder || isPending(dream));
}

/** The dream, ended with the reason it failed. */
export function failed(dream: Dream, failure: string): Dream {
  return { ...dream, phase: 'failed', download: null, failure };
}

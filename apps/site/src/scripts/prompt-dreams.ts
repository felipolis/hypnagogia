/**
 * Types each prompt of a `[data-prompt-dream]` figure, then plays its dream forming, holds
 * the finished image for a moment, and moves on to the next prompt, around and around.
 * Visitors who ask for less motion keep the first prompt and its finished image.
 */

import { prefersStillness } from './motion';

/** The pause between typed letters: an unhurried typist. */
const LETTER_MS = 45;
/** How long a finished dream stays before the next prompt is typed. */
const HOLD_MS = 2600;

interface Dream {
  title: string;
  video: string;
  image: string;
  iterations: number;
}

const wait = (ms: number): Promise<void> =>
  new Promise((resolve) => {
    window.setTimeout(resolve, ms);
  });

async function type(target: HTMLElement, text: string): Promise<void> {
  target.textContent = '';
  for (const letter of text) {
    target.textContent += letter;
    await wait(LETTER_MS);
  }
}

/** Resolves when the video has played to its end. */
function playThrough(video: HTMLVideoElement): Promise<void> {
  return new Promise((resolve, reject) => {
    video.addEventListener(
      'ended',
      () => {
        resolve();
      },
      { once: true },
    );
    video.play().catch(reject);
  });
}

async function cycle(figure: HTMLElement, dreams: Dream[]): Promise<void> {
  const video = figure.querySelector('video');
  const typed = figure.querySelector<HTMLElement>('[data-typed]');
  const title = figure.querySelector<HTMLElement>('[data-title]');
  const iteration = figure.querySelector<HTMLElement>('[data-iteration]');
  const iterations = figure.querySelector<HTMLElement>('[data-iterations]');
  if (!video || !typed || !title || !iteration || !iterations) {
    throw new Error('A prompt dream is missing part of its markup.');
  }
  let current: Dream | undefined;
  video.addEventListener('timeupdate', () => {
    if (current && video.duration) {
      iteration.textContent = String(
        Math.round((video.currentTime / video.duration) * current.iterations),
      );
    }
  });
  for (let index = 0; ; index = (index + 1) % dreams.length) {
    const dream = dreams[index];
    if (!dream) {
      return;
    }
    current = dream;
    await type(typed, dream.title);
    title.textContent = dream.title;
    iterations.textContent = String(dream.iterations);
    video.poster = dream.image;
    video.src = dream.video;
    await playThrough(video);
    await wait(HOLD_MS);
  }
}

export function typeDreams(): void {
  if (prefersStillness()) {
    return;
  }
  for (const figure of document.querySelectorAll<HTMLElement>('[data-prompt-dream]')) {
    const dreams = JSON.parse(figure.dataset.promptDream ?? '[]') as Dream[];
    cycle(figure, dreams).catch((error: unknown) => {
      // The browser refused to play (it can, to save data): the poster stays.
      console.warn('Could not play the dreams.', error);
    });
  }
}

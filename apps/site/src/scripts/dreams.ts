/**
 * Plays the video of a dream forming while its card is hovered or focused, from the first
 * frame each time, and goes back to the finished image afterwards. Visitors who ask for
 * less motion keep the still images.
 */

import { prefersStillness } from './motion';

/** How `play()` fails when `pause()` interrupts it: expected whenever the visitor moves on. */
const ABORTED = 'AbortError';

function bind(card: HTMLElement): void {
  const video = card.querySelector('video');
  if (!video) {
    return;
  }
  const start = (): void => {
    video.currentTime = 0;
    card.dataset.playing = '';
    video.play().catch((error: unknown) => {
      if (error instanceof DOMException && error.name === ABORTED) {
        // The visitor moved on before the video started, and `stop` already showed the still
        // image. A newer `start` may own the card by now, so its state is left alone.
        return;
      }
      // The browser refused to play (it can, to save data): the still image stays.
      delete card.dataset.playing;
      console.warn('Could not play the dream.', error);
    });
  };
  const stop = (): void => {
    delete card.dataset.playing;
    video.pause();
  };
  card.addEventListener('pointerenter', start);
  card.addEventListener('focus', start);
  card.addEventListener('pointerleave', stop);
  card.addEventListener('blur', stop);
}

export function playDreamsOnHover(): void {
  if (prefersStillness()) {
    return;
  }
  for (const card of document.querySelectorAll<HTMLElement>('[data-dream]')) {
    bind(card);
  }
}

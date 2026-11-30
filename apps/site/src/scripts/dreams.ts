/**
 * Plays the video of a dream forming while its card is hovered or focused, from the first
 * frame each time, and goes back to the finished image afterwards. Visitors who ask for
 * less motion keep the still images.
 */

const REDUCED_MOTION = '(prefers-reduced-motion: reduce)';

function bind(card: HTMLElement): void {
  const video = card.querySelector('video');
  if (!video) {
    return;
  }
  const start = (): void => {
    video.currentTime = 0;
    card.dataset.playing = '';
    video.play().catch((error: unknown) => {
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
  if (window.matchMedia(REDUCED_MOTION).matches) {
    return;
  }
  for (const card of document.querySelectorAll<HTMLElement>('[data-dream]')) {
    bind(card);
  }
}

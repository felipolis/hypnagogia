/**
 * Keeps a dream's caption in step with its video: the iteration on screen and a bar that
 * fills as the image settles. The video shows one frame per iteration, evenly, so the
 * playback position says which iteration it is. Dreams play by themselves unless the
 * visitor asks for less motion; then the finished image waits for the play button.
 */

const REDUCED_MOTION = '(prefers-reduced-motion: reduce)';

export function followIterations(): void {
  const still = window.matchMedia(REDUCED_MOTION).matches;
  for (const figure of document.querySelectorAll<HTMLElement>('[data-iterations]')) {
    const video = figure.querySelector('video');
    const counter = figure.querySelector<HTMLElement>('[data-iteration]');
    const bar = figure.querySelector<HTMLElement>('[data-progress-bar]');
    const iterations = Number(figure.dataset.iterations);
    if (!video || !counter || !bar || !iterations) {
      continue;
    }
    video.addEventListener('timeupdate', () => {
      if (!video.duration) {
        return;
      }
      const done = video.currentTime / video.duration;
      counter.textContent = String(Math.min(iterations, Math.round(done * iterations)));
      bar.style.setProperty('--done', String(done));
    });
    if (!still) {
      video.play().catch((error: unknown) => {
        // The browser refused to start it (it can, to save data): the poster stays.
        console.warn('Could not play the dream.', error);
      });
    }
  }
}

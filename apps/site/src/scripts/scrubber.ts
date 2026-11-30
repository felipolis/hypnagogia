/**
 * Moves a dream's video to the iteration its slider shows. The video holds one frame per
 * iteration, evenly spread, so an iteration is a fraction of its duration.
 */

export function scrubIterations(): void {
  for (const figure of document.querySelectorAll<HTMLElement>('[data-scrubber]')) {
    const video = figure.querySelector('video');
    const slider = figure.querySelector<HTMLInputElement>('input[type="range"]');
    const value = figure.querySelector('[data-scrubber-value]');
    const iterations = Number(figure.dataset.iterations);
    if (!video || !slider || !value || !iterations) {
      continue;
    }
    const seek = (): void => {
      value.textContent = slider.value;
      if (video.duration) {
        video.currentTime = (Number(slider.value) / iterations) * video.duration;
      }
    };
    slider.addEventListener('input', seek);
    video.addEventListener('loadedmetadata', seek);
  }
}

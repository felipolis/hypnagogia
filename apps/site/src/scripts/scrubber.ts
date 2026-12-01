/**
 * Moves a dream's video to the iteration its slider shows. The video holds one frame per
 * iteration, evenly spread, so an iteration is a fraction of its duration.
 *
 * A seek started while another is still decoding cancels it, so seeking on every slider
 * event showed no frame at all during a fast drag. Each seek waits for the one before it to
 * show its frame, then goes to wherever the slider is by then.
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
    let shown: number | null = null;
    const seek = (): void => {
      const wanted = Number(slider.value);
      if (!video.duration || video.seeking || wanted === shown) {
        return;
      }
      shown = wanted;
      video.currentTime = (wanted / iterations) * video.duration;
    };
    slider.addEventListener('input', () => {
      value.textContent = slider.value;
      seek();
    });
    video.addEventListener('seeked', seek);
    video.addEventListener('loadedmetadata', seek);
  }
}

/**
 * Draws random crops of a dream the way the engine's `Cutouts` takes them: a square whose
 * side falls between CLIP's input size and the image's shorter side (skewed by the cut
 * power), anywhere in the image, then flipped half the time and turned up to 30 degrees
 * four times in five, as the 2021 notebook's augmentations do.
 */

const REDUCED_MOTION = '(prefers-reduced-motion: reduce)';
const REDRAW_MS = 2400;
const FLIP_CHANCE = 0.5;
const TURN_CHANCE = 0.8;
const MAX_TURN_DEGREES = 30;
const PERCENT = 100;

interface Source {
  width: number;
  height: number;
  cutSize: number;
  cutPower: number;
}

function drawCrop(tile: HTMLElement, source: Source): void {
  const shorter = Math.min(source.width, source.height);
  const smallest = Math.min(shorter, source.cutSize);
  const side = Math.random() ** source.cutPower * (shorter - smallest) + smallest;
  const left = Math.random() * (source.width - side);
  const top = Math.random() * (source.height - side);
  // Scaling the image so the crop fills the tile, and placing the crop's corner at its own.
  tile.style.backgroundSize = `${String((source.width / side) * PERCENT)}% ${String((source.height / side) * PERCENT)}%`;
  const spareX = source.width - side;
  const spareY = source.height - side;
  tile.style.backgroundPosition = `${String(spareX ? (left / spareX) * PERCENT : 0)}% ${String(spareY ? (top / spareY) * PERCENT : 0)}%`;
  const flip = Math.random() < FLIP_CHANCE ? -1 : 1;
  const turn = Math.random() < TURN_CHANCE ? (Math.random() * 2 - 1) * MAX_TURN_DEGREES : 0;
  tile.style.transform = `scaleX(${String(flip)}) rotate(${String(turn)}deg)`;
}

export function animateCutouts(): void {
  const still = window.matchMedia(REDUCED_MOTION).matches;
  for (const figure of document.querySelectorAll<HTMLElement>('[data-cutouts]')) {
    const { image, width, height, cutSize, cutPower } = figure.dataset;
    const tiles = [...figure.querySelectorAll<HTMLElement>('.crops li')];
    if (!image || !width || !height || !cutSize || !cutPower) {
      continue;
    }
    const source = {
      width: Number(width),
      height: Number(height),
      cutSize: Number(cutSize),
      cutPower: Number(cutPower),
    };
    for (const tile of tiles) {
      tile.style.backgroundImage = `url("${image}")`;
    }
    const redraw = (): void => {
      for (const tile of tiles) {
        drawCrop(tile, source);
      }
    };
    redraw();
    if (!still) {
      window.setInterval(redraw, REDRAW_MS);
    }
  }
}

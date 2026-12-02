/**
 * Turns the collection's dreams into the files the website serves: a small H.264 video and
 * a WebP image per work, from the full-quality masters the engine saves.
 *
 *   cd engine && uv run hypnagogia batch ../collection/recipes --out ../collection/.masters
 *   node tools/collection/publish.ts           # the works whose master changed
 *   node tools/collection/publish.ts --force   # every work, after changing a setting below
 *
 * Needs ffmpeg on the PATH. A web file newer than its master is skipped, so a change to the
 * encoding settings reaches the published files only with `--force`. Each file is encoded
 * beside its destination and replaces it only once ffmpeg succeeds, so a failed or interrupted
 * run never leaves a broken file that looks up to date.
 */
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readdirSync, renameSync, rmSync, statSync } from 'node:fs';
import { dirname, join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';

const COLLECTION = fileURLToPath(new URL('../../collection/', import.meta.url));
const RECIPES = join(COLLECTION, 'recipes');
const MASTERS = join(COLLECTION, '.masters');
const MEDIA = join(COLLECTION, 'media');

const RECIPE_EXTENSION = '.json';
const MASTER_VIDEO = 'dream.mp4';
const MASTER_IMAGE = 'dream.png';
// Not .mp4 or .webp, so the website never bundles a file still being written.
const PARTIAL_EXTENSION = '.partial';

// Measured on the coral cathedral (512x288, 300 frames): its 7.4 MB master becomes 1.7 MB,
// with an average SSIM of 0.90 against it (0.95 at CRF 23, for twice the size).
const VIDEO_CRF = 28;
const VIDEO_PRESET = 'slow';
// A frame at most this far from a keyframe, so seeking anywhere decodes a few frames: with
// x264's default of 250, a seek near the end of a dream took up to 125 ms and the "How it
// works" slider froze while dragged. Measured on the coral cathedral: 1.28 MB becomes 1.70 MB.
const VIDEO_KEYFRAME_INTERVAL = 10;
const IMAGE_QUALITY = 85;

const { values: options } = parseArgs({ options: { force: { type: 'boolean', default: false } } });

function recipesIn(folder: string): string[] {
  return readdirSync(folder, { withFileTypes: true, recursive: true })
    .filter((entry) => entry.isFile() && entry.name.endsWith(RECIPE_EXTENSION))
    .map((entry) => join(entry.parentPath, entry.name))
    .sort();
}

function isFresh(output: string, source: string): boolean {
  return (
    !options.force && existsSync(output) && statSync(output).mtimeMs >= statSync(source).mtimeMs
  );
}

/** Runs ffmpeg into a partial file of the given format, then moves it to `output`. */
function encode(output: string, format: string, ...args: string[]): void {
  const partial = `${output}${PARTIAL_EXTENSION}`;
  try {
    execFileSync(
      'ffmpeg',
      ['-hide_banner', '-loglevel', 'error', '-y', ...args, '-f', format, partial],
      {
        stdio: 'inherit',
      },
    );
    renameSync(partial, output);
  } finally {
    // Only left behind when ffmpeg failed; the error itself still propagates.
    rmSync(partial, { force: true });
  }
}

const missing: string[] = [];
let published = 0;
for (const recipe of recipesIn(RECIPES)) {
  const work = relative(RECIPES, recipe).slice(0, -RECIPE_EXTENSION.length).split(sep).join('/');
  const master = join(MASTERS, work);
  const sources = { video: join(master, MASTER_VIDEO), image: join(master, MASTER_IMAGE) };
  if (!existsSync(sources.video) || !existsSync(sources.image)) {
    missing.push(work);
    continue;
  }
  const outputs = { video: join(MEDIA, `${work}.mp4`), image: join(MEDIA, `${work}.webp`) };
  mkdirSync(dirname(outputs.video), { recursive: true });
  if (!isFresh(outputs.video, sources.video)) {
    // Silent, and with its index up front so the browser can play it while it downloads.
    encode(
      outputs.video,
      'mp4',
      '-i',
      sources.video,
      '-c:v',
      'libx264',
      '-preset',
      VIDEO_PRESET,
      '-crf',
      String(VIDEO_CRF),
      '-g',
      String(VIDEO_KEYFRAME_INTERVAL),
      '-pix_fmt',
      'yuv420p',
      '-movflags',
      '+faststart',
      '-an',
    );
    published += 1;
  }
  if (!isFresh(outputs.image, sources.image)) {
    encode(
      outputs.image,
      'webp',
      '-i',
      sources.image,
      '-c:v',
      'libwebp',
      '-quality',
      String(IMAGE_QUALITY),
    );
    published += 1;
  }
}

console.log(`Published ${String(published)} files.`);
if (missing.length > 0) {
  console.error(`Not dreamed yet (${String(missing.length)}):\n  ${missing.join('\n  ')}`);
  process.exitCode = 1;
}

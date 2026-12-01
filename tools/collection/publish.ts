/**
 * Turns the collection's dreams into the files the website serves: a small H.264 video and
 * a WebP image per work, from the full-quality masters the engine saves.
 *
 *   cd engine && uv run hypnagogia batch ../collection/recipes --out ../collection/.masters
 *   node tools/collection/publish.ts
 *
 * Needs ffmpeg on the PATH. Works whose web files are newer than their master are skipped.
 */
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readdirSync, statSync } from 'node:fs';
import { dirname, join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const COLLECTION = fileURLToPath(new URL('../../collection/', import.meta.url));
const RECIPES = join(COLLECTION, 'recipes');
const MASTERS = join(COLLECTION, '.masters');
const MEDIA = join(COLLECTION, 'media');

const RECIPE_EXTENSION = '.json';
const MASTER_VIDEO = 'dream.mp4';
const MASTER_IMAGE = 'dream.png';

// Measured on the collection's 400x400 dreams: CRF 28 is indistinguishable from the master
// at a fifth of its size (0.8 MB instead of 4.5 MB for 300 frames).
const VIDEO_CRF = 28;
const VIDEO_PRESET = 'slow';
// A frame at most this far from a keyframe, so seeking anywhere decodes a few frames: with
// x264's default of 250, a seek near the end of a dream took up to 125 ms and the "How it
// works" slider froze while dragged. Measured on the coral cathedral: 1.28 MB becomes 1.70 MB.
const VIDEO_KEYFRAME_INTERVAL = 10;
const IMAGE_QUALITY = 85;

function recipesIn(folder: string): string[] {
  return readdirSync(folder, { withFileTypes: true, recursive: true })
    .filter((entry) => entry.isFile() && entry.name.endsWith(RECIPE_EXTENSION))
    .map((entry) => join(entry.parentPath, entry.name))
    .sort();
}

function isFresh(output: string, source: string): boolean {
  return existsSync(output) && statSync(output).mtimeMs >= statSync(source).mtimeMs;
}

function ffmpeg(...args: string[]): void {
  execFileSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-y', ...args], {
    stdio: 'inherit',
  });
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
    ffmpeg(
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
      outputs.video,
    );
    published += 1;
  }
  if (!isFresh(outputs.image, sources.image)) {
    ffmpeg(
      '-i',
      sources.image,
      '-c:v',
      'libwebp',
      '-quality',
      String(IMAGE_QUALITY),
      outputs.image,
    );
    published += 1;
  }
}

console.log(`Published ${String(published)} files.`);
if (missing.length > 0) {
  console.error(`Not dreamed yet (${String(missing.length)}):\n  ${missing.join('\n  ')}`);
  process.exitCode = 1;
}

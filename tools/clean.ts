/**
 * Frees the disk of everything working on Hypnagogia generates or downloads: builds, installed
 * dependencies, the AI models, the Atelier's own Python, and the caches of uv and Tauri, which
 * other projects share and fill again when they need them.
 *
 *   pnpm clean:all
 *
 * The script is not called `clean` because `pnpm ci` runs a script of that name before it
 * installs, and installing the dependencies must never delete the models.
 *
 * Only what is listed here is deleted. Dreams, the collection's masters, the Atelier's settings
 * and `.env` files stay, though git ignores some of them too.
 */
import { execFileSync } from 'node:child_process';
import { existsSync, readdirSync, readFileSync, renameSync, rmSync, statfsSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = fileURLToPath(new URL('../', import.meta.url));
const DESKTOP = join(ROOT, 'apps', 'desktop', 'src-tauri');

/** Folders that are generated wherever in the repository they appear. */
const GENERATED = new Set([
  'node_modules',
  '.venv',
  'dist',
  '.astro',
  '.wrangler',
  '__pycache__',
  '.mypy_cache',
  '.pytest_cache',
  '.ruff_cache',
]);

/** The folder the engine and the Atelier share, as both name it. */
const APP_FOLDER = 'Hypnagogia';

const BYTES_PER_GB = 1024 ** 3;

function generatedIn(folder: string): string[] {
  return readdirSync(folder, { withFileTypes: true })
    .filter((entry) => entry.isDirectory() && entry.name !== '.git')
    .flatMap((entry) => {
      const path = join(folder, entry.name);
      return GENERATED.has(entry.name) ? [path] : generatedIn(path);
    });
}

/** The user's local data and cache folders, where Tauri's path API finds them. */
function userFolders(): { data: string; cache: string } {
  const home = homedir();
  switch (process.platform) {
    case 'win32': {
      const local = process.env.LOCALAPPDATA ?? join(home, 'AppData', 'Local');
      return { data: local, cache: local };
    }
    case 'darwin':
      return {
        data: join(home, 'Library', 'Application Support'),
        cache: join(home, 'Library', 'Caches'),
      };
    default:
      return {
        data: process.env.XDG_DATA_HOME ?? join(home, '.local', 'share'),
        cache: process.env.XDG_CACHE_HOME ?? join(home, '.cache'),
      };
  }
}

function userData(): string[] {
  const { data, cache } = userFolders();
  const { identifier } = JSON.parse(readFileSync(join(DESKTOP, 'tauri.conf.json'), 'utf8')) as {
    identifier: string;
  };
  // On macOS the app's data folder also holds its settings, so only its cache goes.
  const webview = process.platform === 'darwin' ? cache : data;
  return [join(data, APP_FOLDER), join(webview, identifier), join(cache, 'tauri')];
}

/**
 * Deletes a folder, whole or not at all: Windows refuses to rename one with a file in use, so an
 * Atelier left open never loses half of its engine.
 */
function remove(folder: string): void {
  const doomed = `${folder}.deleting`;
  // Left behind when an earlier run was interrupted.
  rmSync(doomed, { recursive: true, force: true });
  if (existsSync(folder)) {
    renameSync(folder, doomed);
    rmSync(doomed, { recursive: true });
    console.log(`Deleted ${folder}`);
  }
}

function freeBytes(): number {
  const disk = statfsSync(ROOT);
  return disk.bavail * disk.bsize;
}

const folders = [...generatedIn(ROOT), join(ROOT, 'target'), join(DESKTOP, 'gen'), ...userData()];
const steps = [
  ...folders.map((folder) => ({
    name: folder,
    run: () => {
      remove(folder);
    },
  })),
  {
    name: "uv's cache",
    run: () => {
      execFileSync('uv', ['cache', 'clean'], { stdio: 'inherit' });
    },
  },
];

const before = freeBytes();
const failures: string[] = [];
for (const { name, run } of steps) {
  try {
    run();
  } catch (error) {
    failures.push(`${name}: ${error instanceof Error ? error.message : String(error)}`);
  }
}
console.log(`\nFreed ${((freeBytes() - before) / BYTES_PER_GB).toFixed(1)} GB.`);

if (failures.length > 0) {
  console.error(`\nCould not delete:\n${failures.map((failure) => `  ${failure}`).join('\n')}`);
  console.error('Close the Atelier, its dev server and your editor, then run this again.');
  process.exitCode = 1;
}

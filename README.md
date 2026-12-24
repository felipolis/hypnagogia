<p align="center"><img src="brand/icon.png" alt="Hypnagogia: a crescent moon melting into a glowing cloud" width="128"></p>

# Hypnagogia

A gallery and a desktop atelier for the dreamlike images of **VQGAN+CLIP**, the text-to-image technique that, in 2021, turned a few words into melting landscapes, repeated eyes and impossible architecture.

Hypnagogia keeps that technique alive exactly as it was: the same models, the same optimization loop, the same augmentations. The website shows a curated collection and explains, step by step, how these images come to be. The Atelier lets anyone dream their own: on their own computer, or in Google Colab for those without a graphics card.

<p align="center"><img src="docs/media/website.webp" alt="The website opens on a dream forming behind the words: Dreams from a few words" width="800"></p>

**[Visit the gallery](https://hypnagogia.felipolis.workers.dev)** · [Download the Atelier](https://github.com/felipolis/hypnagogia/releases/latest) for Windows, macOS or Linux, or dream in your browser:

[![Open the Atelier in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/felipolis/hypnagogia/blob/main/engine/notebooks/atelier.ipynb)

## Install

Download the Atelier from the [latest release](https://github.com/felipolis/hypnagogia/releases/latest): the release notes say which file is for which system, and [the website](https://hypnagogia.felipolis.workers.dev/atelier/#downloads) picks it for you.

The installers are not signed yet, so the first launch needs one extra step:

- **Windows:** SmartScreen may say it protected your PC. Choose **More info**, then **Run anyway**.
- **macOS:** the app is not notarized. The first time, open **System Settings › Privacy & Security** and choose **Open Anyway**.
- **Linux:** make the AppImage executable (`chmod +x Hypnagogia_*.AppImage`), or install the `.deb` or `.rpm`.

The first time it opens, the Atelier downloads its dream engine (Python, PyTorch and VQGAN+CLIP, about 3 GB), once. An NVIDIA graphics card with 8 GB, or an Apple silicon Mac, dreams in minutes; without one, dreams run on the processor, far more slowly.

## The engine

`engine/` is a Python package that dreams an image, and a video of it forming, from text prompts. It runs on an NVIDIA GPU, on a Mac's GPU, or (slowly) on any CPU.

Requirements: [uv](https://docs.astral.sh/uv/). It installs the right Python and PyTorch by itself: the CUDA build on Windows and Linux, the regular build on macOS.

```sh
cd engine
uv sync
uv run hypnagogia models
uv run hypnagogia dream "a lighthouse in a sea of clouds | fog:-0.5" --seed 7 --out dreams/lighthouse
```

A dream is saved as `dream.png`, `dream.mp4` and `recipe.json`, the settings that made it (a dream stopped early records the iterations it reached). Models are downloaded on first use and kept in your user data folder (`--models` changes where). Every download is checked against a pinned size and SHA-256: the VQGAN checkpoints, and OpenAI's CLIP weights at a fixed revision of the Hugging Face repositories that OpenCLIP takes them from.

With the default models, a laptop RTX 5060 (8 GB) dreams 400x400 at about 1.8 iterations per second, so the default 300 iterations take about three minutes, and needs 6.3 GB of GPU memory. Memory grows with the size: 256x256 needs 4.2 GB.

A dream needs at least one prompt. Prompts follow the 2021 notebooks' syntax: separate them with `|`, and end one with `:weight` (negative to steer away from it) and `:stop`. Every other setting has a flag; `uv run hypnagogia dream --help` lists them.

Several CLIPs can judge a dream together, as in `clipit`, the library Text2Art dreamed with: `--perceptor vit-b-32 vit-b-16`. Text2Art's three qualities are shortcuts to them, and any flag given after them still wins:

| `--quality` | Critics | Iterations | Cutouts | GPU memory |
| --- | --- | --- | --- | --- |
| `sketch` | ViT-B/32 | 200 | 40 | 5.4 GB |
| `normal` | ViT-B/32 + ViT-B/16 | 350 | 40 | 8.2 GB |
| `fine` | RN50 + ViT-B/32 + ViT-B/16 | 500 | 40 | 10.3 GB |

Text2Art called them draft, normal and better. The memory is the peak PyTorch reserved on a Colab T4 at 400x400, the largest shape the Atelier offers; 512x288 needs about 0.35 GB less. So an 8 GB card dreams `sketch`, a 10 GB card `normal`, and `fine` needs 12 GB. The desktop Atelier starts at the finest quality the graphics card has the memory for, the Colab notebook at `fine`; without `--quality`, the command line dreams with the 2021 notebooks' defaults (ViT-B/32, 300 iterations, 64 cutouts).

### The models

| VQGAN, the painter | Trained on | Codebook |
| --- | --- | --- |
| `imagenet-16384` (default) | ImageNet | 16,384 codes |
| `imagenet-1024` | ImageNet | 1,024 codes |
| `gumbel-8192` | OpenImages | 8,192 codes, Gumbel quantization |

| CLIP, the critic | Released by OpenAI | On an 8 GB GPU (256x256, 64 cutouts) |
| --- | --- | --- |
| `vit-b-32` (default) | January 2021 | 2.2 iterations/s, 4.2 GB |
| `rn50` | January 2021 | 2.7 iterations/s, 5.6 GB |
| `rn101` | March 2021 | 1.2 iterations/s, 6.8 GB |
| `rn50x4` | March 2021 | needs more than 8 GB |
| `vit-b-16` | July 2021 | 2.0 iterations/s, 6.4 GB |
| `rn50x16` | July 2021 | needs more than 8 GB |
| `vit-l-14` | January 2022 | needs more than 8 GB |
| `rn50x64` | January 2022 | needs more than 8 GB |

Measured with ImageNet 16384 on a laptop RTX 5060. The larger CLIPs judge bigger cutouts, or keep far more in memory to compute the gradient, so they need a GPU with more memory.

The list lives in [`engine/src/hypnagogia_engine/catalog.json`](engine/src/hypnagogia_engine/catalog.json).

### In Colab

[`engine/notebooks/atelier.ipynb`](https://colab.research.google.com/github/felipolis/hypnagogia/blob/main/engine/notebooks/atelier.ipynb) installs the engine from this repository and dreams on Colab's GPU, showing the image as it forms, with the same models and settings as everywhere else. Its steps follow the desktop Atelier: describe the dream (prompt, shape and quality), open the lab for the painter, the critics and every 2021 setting, dream, and load a kept `recipe.json` to dream it again, seed and all, at the recipe's own size even when it is not one of the atelier's three shapes. The large CLIPs need more than 8 GB of GPU memory; Colab's paid GPUs, such as the A100, have plenty, though `rn50x64` with 64 cutouts needs the 80 GB A100.

## The website

`apps/site/` is the website, a static [Astro](https://astro.build) site served by Cloudflare Workers: the gallery, an interactive "How it works", the history of VQGAN+CLIP with a source for every date, and the Atelier page. It reads the collection and the engine's `catalog.json` at build time, so the models it describes are the ones the engine runs.

```sh
pnpm dev:site      # http://localhost:4321
pnpm build:site    # into apps/site/dist
```

`packages/design/` is the design system the website and the Atelier share: colours taken from the app icon, type, spacing, motion and layout tokens (`tokens.css`), and the base styles (`base.css`). Icons are [Font Awesome Free](https://fontawesome.com), drawn as inline SVG at build time.

## The Atelier

<p align="center"><img src="docs/media/atelier.webp" alt="The Atelier: an owl with galaxies for eyes, just dreamed, beside the lab's settings" width="800"></p>

`apps/desktop/` is the desktop Atelier, a [Tauri](https://tauri.app) app with a Svelte interface, for Windows, macOS and Linux. Its installer stays small: on the first run it downloads [uv](https://docs.astral.sh/uv/) (checked against a pinned SHA-256), and uv installs Python and the engine with exactly the versions of `engine/uv.lock` into the user's local data folder (`Hypnagogia`, the same folder the engine's command line uses, so models are shared).

A dream needs only a prompt, a shape and one of Text2Art's qualities. The lab opens every other setting, including which critics judge together; changing one by hand leaves the qualities behind. Dream can be pressed again while a dream forms: the new one waits its turn in a queue under the stage, where any dream of the session can be looked at again, a waiting one taken out, and one that ended taken off the row. A dream that failed can be tried again with the same settings, and when Dream cannot be pressed the bar says why, with the way to fix it. My dreams opens each saved dream with its recipe, to dream it again or move it to the system's trash, which also takes it off the row; a dream whose folder was moved or deleted outside the Atelier says so in place of its image.

The app then runs `hypnagogia serve` in the background. The engine reads dream requests as JSON lines on its standard input and answers with events on its standard output: each iteration with a preview, a download's progress, the finished files, or why it failed (`engine/src/hypnagogia_engine/service/messages.py` defines them). A failure ends only that dream, never the engine, and a dream that fails or is cancelled leaves no files behind. Cancelling a dream whose model is still downloading stops the download; the next dream that needs the model resumes it. Dreams are saved, one folder each with its video and recipe, in the user's Pictures folder unless they pick another.

Settings → "Downloaded models" lists the models on disk with the room each takes (marking one whose download stopped midway), and removes any of them, after asking, to free it; a model removed is downloaded again when a dream needs it, and nothing can be removed while a dream forms or waits.

The Atelier keeps its logs (`atelier.log`, `engine.log` and `install.log`) in the `logs` folder of its data folder; Settings → "Show the logs" opens it. A log past 5 MB is kept as `<name>.old` and a new one starts. A settings file it cannot read never stops it: it starts with the default settings and Settings offers to reset them. uv is kept in a folder per pinned release, so an Atelier that pins a newer uv installs it on its next run.

```sh
pnpm dev:desktop      # the app, reloading as the code changes
pnpm build:desktop    # an installer for this system, into target/release/bundle
```

## The collection

The gallery's works are dreamed from the recipes in `collection/recipes/`, one folder per room (the rooms are described in `collection/rooms.json`). Each recipe is a dream's full settings, seed included, so the collection can be dreamed again:

```sh
cd engine
uv run hypnagogia batch ../collection/recipes --out ../collection/.masters
cd ..
node tools/collection/publish.ts      # needs ffmpeg
node tools/collection/publish.ts --force   # every work again, after changing an encoding setting
```

`batch` skips the dreams already made, so it can stop and resume. `engine/notebooks/collection.ipynb` does the same on a large Colab GPU and keeps the masters in Google Drive. `publish.ts` turns the full-quality masters, which stay out of git, into the small H.264 videos and WebP images in `collection/media/` that the website serves.

## Development

Requirements: [Node.js](https://nodejs.org) 22.23.4 or newer, [pnpm](https://pnpm.io) 12, [uv](https://docs.astral.sh/uv/) and [Rust](https://rustup.rs) (the version in `rust-toolchain.toml`), with [the system libraries Tauri needs](https://tauri.app/start/prerequisites/).

Every command runs from the repository root:

```sh
pnpm install --frozen-lockfile
pnpm dev:site           # the website
pnpm dev:desktop        # the Atelier
pnpm verify             # every check CI runs
```

| Script | What it does |
| --- | --- |
| `pnpm dev:site`, `pnpm build:site` | Serves the website while you work on it; builds it into `apps/site/dist` |
| `pnpm dev:desktop`, `pnpm build:desktop` | Opens the Atelier while you work on it; builds an installer for this system |
| `pnpm verify` | All three below, as CI runs them |
| `pnpm verify:interface` | Prettier, ESLint, the type checks, the Vitest tests and the builds |
| `pnpm verify:engine` | The engine's Ruff, mypy and pytest |
| `pnpm verify:rust` | The Atelier's rustfmt, Clippy and tests |
| `pnpm format` | Formats the code with Prettier |
| `pnpm clean:all` | Frees the disk: deletes everything generated or downloaded (see below) |

Each app keeps its own scripts too (`apps/site` and `apps/desktop`); the ones above call them.

Building and dreaming fill the disk: Rust's `target` folder alone can pass 15 GB. `pnpm clean:all` deletes the builds, the installed dependencies, the AI models, the Python the Atelier installed, its logs, and the caches of uv and Tauri (shared with your other projects, which download again what they need). It keeps your dreams, the collection's masters, the Atelier's settings and any `.env` file. Close the Atelier first, and expect the next run to download and compile everything again.

### Commits and releases

Commits follow [Conventional Commits](https://www.conventionalcommits.org) (`feat:`, `fix:`, `docs:`…). On every push to `main`, release-please keeps a release pull request with the next version and its changelog; merging it runs every check above on the release, then builds the Atelier's installers, writes a "Which file do I download?" guide into the release notes and publishes it. Commits that only change what the Atelier does not ship (the website, the collection and its tools, the Colab notebooks, the engine's tests, `packages/releases`, `docs/` and this README) make no release, so installed copies are only offered real updates. The website deploys to Cloudflare Workers whenever it changes on `main`.

The workflows pin every action by its commit; Dependabot proposes the updates.

Repository secrets: `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` for the website; `TAURI_SIGNING_PRIVATE_KEY` and `TAURI_SIGNING_PRIVATE_KEY_PASSWORD` for signed updates of the Atelier. Repository variable: `SITE_URL`, the website's address, which the download guide links to (left unset, the guide leaves the website out).

## Project structure

```
engine/                 The dream engine (Python)
  src/hypnagogia_engine/
    vqgan/              VQGAN's encoder, decoder and codebooks, and loading the published checkpoints
    dreaming/           Prompts, cutouts and the optimization loop
    service/            The engine as a service for the Atelier: JSON requests in, events out
    catalog.json        Every model a dream can use, with its pinned downloads
  notebooks/            The Atelier for Colab, and the notebook that dreams the collection there
  LICENSES/             Licenses of the code the engine ports
apps/
  desktop/              The Atelier (Tauri and Svelte): installs the engine, then dreams with it
  site/                 The website (Astro): the gallery, how it works, history and the Atelier
packages/
  design/               The design system: tokens and base styles shared by the site and the Atelier
  releases/             What each release file is and who it is for
collection/             The gallery: its rooms, the recipe of every work and their web media
brand/                  The artwork: the app icon, made in Google Flow
docs/media/             The screenshots in this README
tools/
  clean.ts              Deletes everything generated or downloaded, for `pnpm clean:all`
  collection/           Turns the dreamed masters into the website's media
  release/              Writes the download guide into each release
```

## Credits

The dream loop is Katherine Crowson's VQGAN+CLIP, with the augmentations of the 2021 "VQGAN+CLIP (Updated)" notebook. VQGAN is by Patrick Esser, Robin Rombach and Björn Ommer ([taming-transformers](https://github.com/CompVis/taming-transformers)); CLIP is by OpenAI, loaded through [OpenCLIP](https://github.com/mlfoundations/open_clip). Their licenses are in [`engine/LICENSES`](engine/LICENSES).

## License

[MIT](LICENSE)

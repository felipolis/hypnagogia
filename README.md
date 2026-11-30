<p align="center"><img src="brand/icon.png" alt="Hypnagogia: a crescent moon melting into a glowing cloud" width="128"></p>

# Hypnagogia

A gallery and a desktop atelier for the dreamlike images of **VQGAN+CLIP**, the text-to-image technique that, in 2021, turned a few words into melting landscapes, repeated eyes and impossible architecture.

Hypnagogia keeps that technique alive exactly as it was: the same models, the same optimization loop, the same augmentations. The website shows a curated collection and explains, step by step, how these images come to be. The desktop app (the Atelier) lets anyone dream their own on their own computer.

> **Status:** the dream engine works. The website and the Atelier are next.

## The engine

`engine/` is a Python package that dreams an image, and a video of it forming, from text prompts. It runs on an NVIDIA GPU, on a Mac's GPU, or (slowly) on any CPU.

Requirements: [uv](https://docs.astral.sh/uv/). It installs the right Python and PyTorch by itself: the CUDA build on Windows and Linux, the regular build on macOS.

```sh
cd engine
uv sync
uv run hypnagogia models
uv run hypnagogia dream "a lighthouse in a sea of clouds | fog:-0.5" --seed 7 --out dreams/lighthouse
```

A dream is saved as `dream.png`, `dream.mp4` and `recipe.json`, the settings that made it. Models are downloaded on first use, checked against pinned SHA-256 checksums, and kept in your user data folder (`--models` changes where).

With the default models, a laptop RTX 5060 (8 GB) dreams 400x400 at about 1.8 iterations per second, so the default 300 iterations take about three minutes, and needs 6.3 GB of GPU memory. Memory grows with the size: 256x256 needs 4.2 GB.

Prompts follow the 2021 notebooks' syntax: separate them with `|`, and end one with `:weight` (negative to steer away from it) and `:stop`. Every other setting has a flag; `uv run hypnagogia dream --help` lists them.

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

## Development

Requirements: [Node.js](https://nodejs.org) 22.23 or newer, [pnpm](https://pnpm.io) 12 and [uv](https://docs.astral.sh/uv/).

Checks, as CI runs them:

```sh
pnpm install
pnpm format:check && pnpm lint && pnpm check && pnpm test

cd engine
uv run ruff format --check && uv run ruff check && uv run mypy && uv run pytest
```

### Commits and releases

Commits follow [Conventional Commits](https://www.conventionalcommits.org) (`feat:`, `fix:`, `docs:`…). On every push to `main`, release-please keeps a release pull request with the next version and its changelog; merging it builds the Atelier's installers, writes a "Which file do I download?" guide into the release notes and publishes it. The website deploys to Cloudflare Workers whenever it changes on `main`.

Repository secrets: `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` for the website; `TAURI_SIGNING_PRIVATE_KEY` and `TAURI_SIGNING_PRIVATE_KEY_PASSWORD` for signed updates of the Atelier.

## Project structure

```
engine/                 The dream engine (Python)
  src/hypnagogia_engine/
    vqgan/              VQGAN's encoder, decoder and codebooks, and loading the published checkpoints
    dreaming/           Prompts, cutouts and the optimization loop
    catalog.json        Every model a dream can use, with its pinned downloads
  LICENSES/             Licenses of the code the engine ports
packages/
  releases/             What each release file is and who it is for
brand/                  The artwork: the app icon, made in Google Flow
tools/release/          The script that writes the download guide into each release
```

## Credits

The dream loop is Katherine Crowson's VQGAN+CLIP, with the augmentations of the 2021 "VQGAN+CLIP (Updated)" notebook. VQGAN is by Patrick Esser, Robin Rombach and Björn Ommer ([taming-transformers](https://github.com/CompVis/taming-transformers)); CLIP is by OpenAI, loaded through [OpenCLIP](https://github.com/mlfoundations/open_clip). Their licenses are in [`engine/LICENSES`](engine/LICENSES).

## License

[MIT](LICENSE)

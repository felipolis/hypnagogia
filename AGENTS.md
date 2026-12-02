# Agent guide

Instructions for AI coding agents (and a useful checklist for humans) working on Hypnagogia.
Read [README.md](README.md) first for what the project is, its layout and its commands.

## The quality bar

This project values clean, readable, professional code over speed of delivery. These rules are
not optional:

- **Fix root causes, never symptoms.** No workarounds, hacks, magic delays, retries that hide a
  bug, or special cases for one reported input. If the right fix is larger than the task, say
  so instead of patching around it.
- **Measure before you claim.** Check the official documentation or the dependency's source
  before saying something works or doesn't, and back behavior changes with a test or a
  measurement. Say plainly what you could not verify.
- **Never silence a tool.** Don't add `# type: ignore`, `# noqa`, `eslint-disable`,
  `@ts-ignore`, `as any` or `--no-verify` to make a check pass. Fix the code. If a suppression
  is truly justified, it needs a comment explaining why, and the change must call it out.
- **Never swallow errors.** No bare `except`, empty `catch` or failure turned into a default.
  Handle the error, propagate it, or report it with context.
- **No magic numbers.** Every number that means something gets a named constant, and a comment
  when its value was chosen or measured.
- **No dead code or leftovers.** Delete unused functions, exports, styles, dependencies and
  files, along with commented-out code. Don't leave `TODO`s behind.
- **Keep the structure.** Put code where its responsibility lives (see below), one concern per
  module. No catch-all `utils`/`helpers` files.
- **Write for the next reader.** Clear names over comments; comments explain _why_, not what.
  Every Python module starts with a docstring. Keep comments true when the code changes.
- **Stay in scope.** Change what the task needs, nothing unrelated.
- **Write Conventional Commits.** Releases and the changelog are generated from commit messages
  (`feat:`, `fix:`, `docs:`, `refactor:`, `ci:`, `chore:`…; `!` marks a breaking change), so
  write them for the people reading the release notes. Never bump versions or tag by hand.

## Architecture rules

- **`engine/`** is the dream engine, a Python package. It knows nothing about the website or
  the desktop app; they use it through its command line and its service mode (`hypnagogia
  serve`).
- **`engine/src/hypnagogia_engine/vqgan/`** ports only the parts of taming-transformers that
  dreaming needs. Its modules keep the original attribute names, so published checkpoints load
  with `strict=True`; never rename them.
- **The dream loop stays faithful to 2021.** `dreaming/` reproduces Katherine Crowson's
  VQGAN+CLIP and the "VQGAN+CLIP (Updated)" notebook: the cutouts, augmentations, spherical
  distance loss, Adam on the latents and clamping. Several critics judging together, and the
  three qualities (`dreaming/quality.py`), follow `clipit`, the library Text2Art dreamed with.
  Don't "improve" the algorithm; the point of the project is that its images look like the ones
  people made back then.
- **`engine/notebooks/` only use the engine's public API** (`hypnagogia_engine`), so local and
  Colab dreams are made the same way. Their dropdowns must list exactly the catalog's models, the
  qualities and the collection's rooms (a test checks it), and they are saved without outputs.
- **`catalog.json` is the single list of models.** The engine downloads and loads what it
  describes, and the website and the Atelier present the same entries. Every download is
  pinned by size and SHA-256.
- **Checkpoints load with `weights_only=True`**, which runs no code from the file. Never load a
  checkpoint with `weights_only=False`.
- **The repository root is only the workspace**: shared tooling, scripts in `tools/` and the
  version catalog in `pnpm-workspace.yaml`. A JavaScript dependency used by more than one
  package takes its version from that catalog (`catalog:`).
- **`packages/releases`** says what each release file is and who it is for, so the website's
  download buttons and the release notes' download guide never disagree.

## Stack conventions

Follow the official guidance of each tool; when in doubt, check its documentation instead of
guessing.

### Python (the engine)

- Python 3.13, managed by uv. Use `uv add` and `uv sync`; commit `uv.lock`.
- PyTorch comes from PyTorch's CUDA 13.0 index on Windows and Linux and from PyPI on macOS, as
  `pyproject.toml` configures. Don't add other indexes per machine.
- Must pass `ruff format`, `ruff check` (every rule, with the exceptions explained in
  `pyproject.toml`) and `mypy` in strict mode. Where PyTorch returns `Any` (calling a module),
  annotate the result instead of loosening mypy.
- Validated data (settings, the catalog, configs, recipes) are Pydantic models; JSON leaves the
  engine in camelCase.
- Tests live in `engine/tests/` and run on the CPU, so CI needs no GPU.

### TypeScript

- TypeScript is strict. Must pass Prettier, ESLint (`strictTypeChecked`) and `tsc`.
- Logic that can be tested without a browser has Vitest tests next to the code (`*.test.ts`).
- Use `pnpm`, never `npm` or `yarn`. Commit `pnpm-lock.yaml`.

## Before you finish

Run every check CI runs, from the repository root, and make sure it passes with zero warnings:

```sh
pnpm format:check && pnpm lint && pnpm check && pnpm test
pnpm --recursive run build

cd engine
uv run ruff format --check && uv run ruff check && uv run mypy && uv run pytest
cd ..

cargo fmt --all --check
cargo clippy --workspace --all-targets --locked -- --deny warnings
cargo test --workspace --locked
```

Then update [README.md](README.md) when behavior, setup or commands change, and report
honestly what was verified and what was not.

"""The `hypnagogia` command: dream from the terminal, and list the models.

hypnagogia models
hypnagogia dream "a lighthouse in a sea of clouds | fog:-0.5" --seed 7 --out dreams/lighthouse
hypnagogia dream "a cathedral made of coral" --quality fine --out dreams/cathedral
hypnagogia batch recipes/ --out dreams/
hypnagogia serve
"""

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import torch
from platformdirs import user_data_path
from pydantic import ValidationError

from hypnagogia_engine.catalog import UnknownModelError, load_catalog
from hypnagogia_engine.dreaming.dreamer import Dreamer, best_device
from hypnagogia_engine.dreaming.prompts import PromptError, parse_prompts
from hypnagogia_engine.dreaming.quality import QUALITIES, Quality
from hypnagogia_engine.dreaming.settings import (
    DEFAULT_CUT_POWER,
    DEFAULT_CUTOUTS,
    DEFAULT_ITERATIONS,
    DEFAULT_SIDE,
    DEFAULT_STEP_SIZE,
    DreamSettings,
)
from hypnagogia_engine.recording import RECIPE_NAME, Recorder
from hypnagogia_engine.service import serve
from hypnagogia_engine.store import ModelStore

APP_NAME = "Hypnagogia"
MODELS_FOLDER = "models"
SIZE_SEPARATOR = "x"
RECIPE_PATTERN = "*.json"
# How often, in iterations, a dream reports its progress.
REPORT_EVERY = 25
PERCENT = 100


def _size(value: str) -> tuple[int, int]:
    width, _, height = value.partition(SIZE_SEPARATOR)
    try:
        return int(width), int(height)
    except ValueError:
        message = f"{value!r} is not a size like 400x400."
        raise argparse.ArgumentTypeError(message) from None


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hypnagogia", description=__doc__.splitlines()[0])
    parser.add_argument(
        "--models",
        type=Path,
        default=user_data_path(APP_NAME, appauthor=False) / MODELS_FOLDER,
        help="where downloaded models are kept (default: %(default)s)",
    )
    commands = parser.add_subparsers(required=True)
    models = commands.add_parser("models", help="list the models a dream can use")
    models.set_defaults(handler=_list_models)

    catalog = load_catalog()
    dream = commands.add_parser("dream", help="dream an image and a video from prompts")
    dream.set_defaults(handler=_dream)
    dream.add_argument("prompts", help='prompts separated by "|", each maybe ending in :weight')
    dream.add_argument("--out", type=Path, required=True, help="the folder to save the dream in")
    dream.add_argument(
        "--vqgan",
        default=catalog.defaults.vqgan,
        choices=[entry.id for entry in catalog.vqgans],
        help="the VQGAN that paints (default: %(default)s)",
    )
    dream.add_argument(
        "--quality",
        type=Quality,
        choices=list(Quality),
        help="Text2Art's shortcut to the critics, iterations and cutouts; the flags below win",
    )
    dream.add_argument(
        "--perceptor",
        nargs="+",
        choices=[entry.id for entry in catalog.perceptors],
        help=f"the CLIP models that judge together (default: {catalog.defaults.perceptor})",
    )
    dream.add_argument("--size", type=_size, default=(DEFAULT_SIDE, DEFAULT_SIDE))
    dream.add_argument("--iterations", type=int, help=f"(default: {DEFAULT_ITERATIONS})")
    dream.add_argument("--step-size", type=float, default=DEFAULT_STEP_SIZE)
    dream.add_argument("--cutouts", type=int, help=f"(default: {DEFAULT_CUTOUTS})")
    dream.add_argument("--cut-power", type=float, default=DEFAULT_CUT_POWER)
    dream.add_argument("--seed", type=int)
    dream.add_argument("--init-image", type=Path)
    dream.add_argument("--init-weight", type=float, default=0.0)

    batch = commands.add_parser(
        "batch", help="dream every recipe in a folder, skipping the ones already dreamed"
    )
    batch.set_defaults(handler=_batch)
    batch.add_argument("recipes", type=Path, help="a folder of recipes (JSON), read recursively")
    batch.add_argument(
        "--out", type=Path, required=True, help="where the dreams go, laid out like the recipes"
    )

    service = commands.add_parser(
        "serve", help="take dream requests as JSON lines on standard input (for the Atelier)"
    )
    service.set_defaults(handler=_serve)
    return parser


def _serve(_arguments: argparse.Namespace, store: ModelStore) -> None:
    serve(store.root)


def _list_models(_arguments: argparse.Namespace, store: ModelStore) -> None:
    catalog = load_catalog()
    print("VQGAN (--vqgan):")
    for vqgan in catalog.vqgans:
        state = "downloaded" if store.has_vqgan(vqgan) else "not downloaded yet"
        print(f"  {vqgan.id:<16} {vqgan.name} ({state})")
    print("CLIP (--perceptor, one or more):")
    for perceptor in catalog.perceptors:
        print(f"  {perceptor.id:<16} {perceptor.name}")
    print("Quality (--quality):")
    for quality, preset in QUALITIES.items():
        critics = " + ".join(preset.perceptors)
        print(f"  {quality:<16} {critics}, {preset.iterations} iterations")


def _report_download(done: int, total: int) -> None:
    finished = done >= total
    print(f"\rDownloading the VQGAN: {done * PERCENT // total}%", end="\n" if finished else "")


@dataclass(frozen=True)
class _StartingPoint:
    """The critics, iterations and cutouts a dream starts from, before its own flags."""

    perceptors: tuple[str, ...]
    iterations: int
    cutouts: int


def _starting_point(quality: Quality | None) -> _StartingPoint:
    if quality is not None:
        preset = QUALITIES[quality]
        return _StartingPoint(preset.perceptors, preset.iterations, preset.cutouts)
    return _StartingPoint((load_catalog().defaults.perceptor,), DEFAULT_ITERATIONS, DEFAULT_CUTOUTS)


def _dream(arguments: argparse.Namespace, store: ModelStore) -> None:
    width, height = arguments.size
    start = _starting_point(arguments.quality)
    settings = DreamSettings(
        prompts=parse_prompts(arguments.prompts),
        vqgan=arguments.vqgan,
        perceptors=start.perceptors if arguments.perceptor is None else arguments.perceptor,
        width=width,
        height=height,
        iterations=start.iterations if arguments.iterations is None else arguments.iterations,
        step_size=arguments.step_size,
        cutouts=start.cutouts if arguments.cutouts is None else arguments.cutouts,
        cut_power=arguments.cut_power,
        seed=arguments.seed,
        init_image=arguments.init_image,
        init_weight=arguments.init_weight,
    )
    _record(_dreamer(store), settings, arguments.out)


def _batch(arguments: argparse.Namespace, store: ModelStore) -> None:
    dreamer = _dreamer(store)
    recipes = sorted(arguments.recipes.rglob(RECIPE_PATTERN))
    too_large: list[str] = []
    for number, recipe in enumerate(recipes, start=1):
        name = recipe.relative_to(arguments.recipes).with_suffix("").as_posix()
        folder = arguments.out / name
        # The recipe is the last file a dream saves, so its presence means the dream is whole.
        if (folder / RECIPE_NAME).exists():
            print(f"[{number}/{len(recipes)}] {name}: already dreamed")
            continue
        print(f"[{number}/{len(recipes)}] {name}")
        try:
            settings = DreamSettings.model_validate_json(recipe.read_text(encoding="utf-8"))
        except ValidationError as error:
            sys.exit(f"{recipe} is not a recipe that can be dreamed:\n{error}")
        if not _record_if_it_fits(dreamer, settings, folder):
            # The next recipes may use smaller models: go on with them.
            too_large.append(name)
            print("  Skipped: it needs more GPU memory than this machine has.")
    if too_large:
        listed = "\n  ".join(too_large)
        sys.exit(f"{len(too_large)} recipes need more GPU memory:\n  {listed}")


def _record_if_it_fits(dreamer: Dreamer, settings: DreamSettings, folder: Path) -> bool:
    """Dream and save a recipe; False, with the GPU memory it took freed, if it did not fit."""
    try:
        _record(dreamer, settings, folder)
    except torch.OutOfMemoryError:
        ran_out = True
    else:
        ran_out = False
    if ran_out:
        # Freed only after the except clause: until it ends, the exception keeps the failed
        # dream's frames and tensors alive (PyTorch FAQ, "My out of memory exception handler
        # can't allocate memory").
        torch.cuda.empty_cache()
    return not ran_out


def _dreamer(store: ModelStore) -> Dreamer:
    return Dreamer(load_catalog(), store, best_device(), download_progress=_report_download)


def _record(dreamer: Dreamer, settings: DreamSettings, folder: Path) -> None:
    dream = dreamer.dream(settings)
    print(f"Dreaming {dream.width}x{dream.height} with seed {dream.seed}.")
    with Recorder(folder, dream.width, dream.height, settings.iterations) as recorder:
        for step in dream.steps:
            recorder.add(step)
            if step.iteration % REPORT_EVERY == 0:
                print(f"  iteration {step.iteration:>5}  loss {step.loss:.4f}")
        recording = recorder.finish(
            settings.model_copy(update={"seed": dream.seed}), dream.width, dream.height
        )
    print(f"Saved {recording.image}, {recording.video} and {recording.recipe}.")


def main() -> None:
    """Run the command line."""
    parser = _parser()
    arguments = parser.parse_args()
    try:
        arguments.handler(arguments, ModelStore(arguments.models))
    except (PromptError, UnknownModelError, ValidationError) as error:
        # Settings that cannot be dreamed are a mistake in the command, not a crash.
        parser.error(str(error))

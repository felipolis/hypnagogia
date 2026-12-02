"""The dream itself: VQGAN paints, CLIP judges, and the latents move towards the prompts.

The loop is Katherine Crowson's VQGAN+CLIP (MIT, see `LICENSES/vqgan-clip.txt`): start
from random codebook vectors, decode them into an image, score augmented cutouts of it
against the prompts with CLIP, and let Adam nudge the vectors to score better.

Several CLIP models can judge together, as in `clipit`, the library Text2Art dreamed with:
critics that judge images of the same size share one batch of cutouts, and their scores
add up.
"""

import secrets
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import torch
from PIL import Image
from torch.nn import functional as F  # noqa: N812
from torchvision.transforms.functional import to_tensor

from hypnagogia_engine.catalog import Catalog
from hypnagogia_engine.dreaming.cutouts import Cutouts
from hypnagogia_engine.dreaming.gradients import clamp_with_grad, snap_to_codebook
from hypnagogia_engine.dreaming.prompts import PromptLoss
from hypnagogia_engine.dreaming.settings import DreamSettings
from hypnagogia_engine.perceptor import Perceptor
from hypnagogia_engine.store import ModelStore
from hypnagogia_engine.vqgan import Vqgan, load_vqgan
from hypnagogia_engine.weights import Progress

SEED_BITS = 32
MAX_CHANNEL_VALUE = 255


@dataclass(frozen=True)
class DreamStep:
    """One iteration of a dream: the image as it stood, and how far it was from the prompts."""

    iteration: int
    loss: float
    # `(height, width, 3)` bytes, ready to save or stream.
    frame: torch.Tensor


@dataclass(frozen=True)
class _Grid:
    """How many latents wide and tall the image is."""

    columns: int
    rows: int


@dataclass(frozen=True)
class Dream:
    """A dream under way: its steps, and the seed it was started with."""

    seed: int
    width: int
    height: int
    steps: Iterator[DreamStep]


def best_device() -> torch.device:
    """The fastest device this machine offers: an NVIDIA GPU, a Mac's GPU or the CPU."""
    if torch.cuda.is_available():
        return torch.device("cuda")
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


class Dreamer:
    """Dreams with the catalog's models, keeping the last ones used loaded."""

    def __init__(
        self,
        catalog: Catalog,
        store: ModelStore,
        device: torch.device,
        *,
        download_progress: Progress | None = None,
    ) -> None:
        self._catalog = catalog
        self._store = store
        self._device = device
        self._download_progress = download_progress
        self._vqgan: tuple[str, Vqgan] | None = None
        self._perceptors: dict[str, Perceptor] = {}

    def dream(self, settings: DreamSettings) -> Dream:
        """Start a dream; its steps are computed as they are read."""
        seed = settings.seed if settings.seed is not None else secrets.randbits(SEED_BITS)
        vqgan = self._load_vqgan(settings.vqgan)
        perceptors = self._load_perceptors(settings.perceptors)
        # The image is a grid of latents, so its sides snap down to whole latents.
        factor = vqgan.shape.downsampling_factor
        grid = _Grid(columns=settings.width // factor, rows=settings.height // factor)
        return Dream(
            seed=seed,
            width=grid.columns * factor,
            height=grid.rows * factor,
            steps=self._steps(settings, seed, grid, vqgan, perceptors),
        )

    def _steps(
        self,
        settings: DreamSettings,
        seed: int,
        grid: "_Grid",
        vqgan: Vqgan,
        perceptors: list[Perceptor],
    ) -> Iterator[DreamStep]:
        torch.manual_seed(seed)
        codes = vqgan.codebook.codes
        columns, rows = grid.columns, grid.rows

        if settings.init_image is not None:
            factor = vqgan.shape.downsampling_factor
            latents = self._encode(vqgan, settings.init_image, columns * factor, rows * factor)
        else:
            picks = torch.randint(vqgan.codebook.size, [rows * columns], device=self._device)
            one_hot = F.one_hot(picks, vqgan.codebook.size).to(codes.dtype)
            latents = (one_hot @ codes).view([1, rows, columns, -1]).permute(0, 3, 1, 2)
        initial = latents.clone()
        latents.requires_grad_()
        optimizer = torch.optim.Adam([latents], lr=settings.step_size)
        lowest = codes.min(dim=0).values[None, :, None, None]
        highest = codes.max(dim=0).values[None, :, None, None]

        critics = [_Critic.of(perceptor, settings) for perceptor in perceptors]
        # One cutter per crop size, in the critics' order, so a single critic cuts as before.
        cutters = {
            critic.perceptor.input_size: Cutouts(
                critic.perceptor.input_size, settings.cutouts, settings.cut_power
            )
            for critic in critics
        }

        for iteration in range(settings.iterations):
            optimizer.zero_grad()
            image = self._paint(vqgan, latents)
            crops = {size: cut(image) for size, cut in cutters.items()}
            losses = [loss for critic in critics for loss in critic.judge(crops)]
            if settings.init_weight:
                losses.append(F.mse_loss(latents, initial) * settings.init_weight / 2)
            loss = torch.stack(losses).sum()
            yield DreamStep(iteration=iteration, loss=loss.detach().item(), frame=_to_frame(image))
            torch.autograd.backward(loss)
            optimizer.step()
            with torch.no_grad():
                latents.copy_(latents.maximum(lowest).minimum(highest))

    def _paint(self, vqgan: Vqgan, latents: torch.Tensor) -> torch.Tensor:
        snapped = snap_to_codebook(latents.movedim(1, 3), vqgan.codebook.codes).movedim(3, 1)
        return clamp_with_grad(vqgan.decode(snapped).add(1).div(2), 0, 1)

    def _encode(self, vqgan: Vqgan, path: Path, width: int, height: int) -> torch.Tensor:
        with Image.open(path) as source:
            picture = source.convert("RGB").resize((width, height), Image.Resampling.LANCZOS)
        pixels = to_tensor(picture).to(self._device).unsqueeze(0) * 2 - 1
        with torch.no_grad():
            return vqgan.encode(pixels)

    def _load_vqgan(self, model_id: str) -> Vqgan:
        if self._vqgan is None or self._vqgan[0] != model_id:
            # Let the previous model go before the next one takes its memory.
            self._vqgan = None
            entry = self._catalog.vqgan(model_id)
            files = self._store.ensure_vqgan(entry, self._download_progress)
            model = load_vqgan(files.config, files.checkpoint).to(self._device)
            self._vqgan = (model_id, model)
        return self._vqgan[1]

    def _load_perceptors(self, model_ids: tuple[str, ...]) -> list[Perceptor]:
        # Let the critics this dream does not use go before the new ones take their memory.
        self._perceptors = {
            model_id: perceptor
            for model_id, perceptor in self._perceptors.items()
            if model_id in model_ids
        }
        for model_id in model_ids:
            if model_id not in self._perceptors:
                entry = self._catalog.perceptor(model_id)
                weights = self._store.ensure_perceptor(entry, self._download_progress)
                self._perceptors[model_id] = Perceptor(entry, weights, self._device)
        return [self._perceptors[model_id] for model_id in model_ids]


@dataclass(frozen=True)
class _Critic:
    """A CLIP model and the prompts as it understands them."""

    perceptor: Perceptor
    targets: list[PromptLoss]

    @classmethod
    def of(cls, perceptor: Perceptor, settings: DreamSettings) -> "_Critic":
        """A critic of this dream's prompts."""
        targets = [
            PromptLoss(perceptor.embed_text(prompt.text), prompt.weight, prompt.stop)
            for prompt in settings.prompts
        ]
        return cls(perceptor, targets)

    def judge(self, crops: dict[int, torch.Tensor]) -> list[torch.Tensor]:
        """How far the crops cut for this critic are from each prompt."""
        embeds = self.perceptor.embed_images(crops[self.perceptor.input_size])
        return [target(embeds) for target in self.targets]


def _to_frame(image: torch.Tensor) -> torch.Tensor:
    pixels = image.detach()[0].mul(MAX_CHANNEL_VALUE).clamp(0, MAX_CHANNEL_VALUE)
    return pixels.to(torch.uint8).permute(1, 2, 0).cpu()

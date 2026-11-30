"""Keeps a dream: the video of it forming, the final image, and the recipe that made it."""

import subprocess
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType
from typing import IO, Self

import imageio_ffmpeg
from PIL import Image
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from hypnagogia_engine.dreaming.dreamer import DreamStep
from hypnagogia_engine.dreaming.settings import DreamSettings

VIDEO_NAME = "dream.mp4"
IMAGE_NAME = "dream.png"
RECIPE_NAME = "recipe.json"
# The 2021 notebooks fit every video into about this long, within this frame rate.
VIDEO_SECONDS = 15
MIN_FPS = 10
MAX_FPS = 30
# H.264 at a quality where compression artefacts do not blur the codebook's textures.
VIDEO_QUALITY_CRF = 17
VIDEO_PRESET = "slow"
JSON_INDENT = 2


class Recipe(BaseModel):
    """What a dream was made with and what came out, saved next to it."""

    model_config = ConfigDict(frozen=True, alias_generator=to_camel, validate_by_name=True)

    settings: DreamSettings
    width: int
    height: int
    final_loss: float


@dataclass(frozen=True)
class Recording:
    """The files a finished dream was saved to."""

    video: Path
    image: Path
    recipe: Path


def frame_rate(frames: int) -> float:
    """The frame rate that plays `frames` in about `VIDEO_SECONDS`, within bounds."""
    return min(max(frames / VIDEO_SECONDS, MIN_FPS), MAX_FPS)


class Recorder:
    """Encodes a dream's frames into a video while it is dreamed, then saves the rest."""

    def __init__(self, folder: Path, width: int, height: int, frames: int) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        self._paths = Recording(
            video=folder / VIDEO_NAME, image=folder / IMAGE_NAME, recipe=folder / RECIPE_NAME
        )
        self._last: DreamStep | None = None
        self._encoder = subprocess.Popen(  # noqa: S603 - the bundled ffmpeg, fixed arguments.
            [
                imageio_ffmpeg.get_ffmpeg_exe(),
                "-y",
                "-loglevel", "error",
                "-f", "rawvideo",
                "-pix_fmt", "rgb24",
                "-s", f"{width}x{height}",
                "-r", f"{frame_rate(frames):g}",
                "-i", "-",
                "-c:v", "libx264",
                "-preset", VIDEO_PRESET,
                "-crf", str(VIDEO_QUALITY_CRF),
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                str(self._paths.video),
            ],
            stdin=subprocess.PIPE,
        )  # fmt: skip

    def __enter__(self) -> Self:
        """Start recording."""
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Stop the encoder, even when the dream failed."""
        self._stdin.close()
        self._encoder.wait()

    @property
    def _stdin(self) -> IO[bytes]:
        stdin = self._encoder.stdin
        if stdin is None:
            message = "The video encoder has no input stream."
            raise RuntimeError(message)
        return stdin

    def add(self, step: DreamStep) -> None:
        """Append a step's frame to the video."""
        self._stdin.write(step.frame.numpy().tobytes())
        self._last = step

    def finish(self, settings: DreamSettings, width: int, height: int) -> Recording:
        """Close the video and save the final image and the recipe."""
        if self._last is None:
            message = "A dream needs at least one step to be saved."
            raise RuntimeError(message)
        self._stdin.close()
        if self._encoder.wait() != 0:
            message = f"ffmpeg could not encode {self._paths.video}."
            raise RuntimeError(message)
        Image.fromarray(self._last.frame.numpy()).save(self._paths.image)
        recipe = Recipe(settings=settings, width=width, height=height, final_loss=self._last.loss)
        self._paths.recipe.write_text(
            recipe.model_dump_json(by_alias=True, indent=JSON_INDENT), encoding="utf-8"
        )
        return self._paths

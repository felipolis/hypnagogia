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
        self._recorded = 0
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
            # The service's standard output carries its protocol alone.
            stdout=subprocess.DEVNULL,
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
        try:
            self._end_input()
        except RuntimeError:
            # When the dream failed, its own error is the one to report, and the video it
            # leaves unfinished is not kept; otherwise the encoder's failure is the error.
            if error is None:
                raise
        finally:
            self._encoder.wait()

    @property
    def _stdin(self) -> IO[bytes]:
        stdin = self._encoder.stdin
        if stdin is None:
            message = "The video encoder has no input stream."
            raise RuntimeError(message)
        return stdin

    @property
    def recorded(self) -> int:
        """How many steps the video holds so far."""
        return self._recorded

    def add(self, step: DreamStep) -> None:
        """Append a step's frame to the video."""
        try:
            self._stdin.write(step.frame.numpy().tobytes())
        except OSError as error:
            # The pipe breaks when ffmpeg has stopped; its exit code says it failed.
            raise RuntimeError(self._encoding_failed()) from error
        self._last = step
        self._recorded += 1

    def finish(self, settings: DreamSettings, width: int, height: int) -> Recording:
        """Close the video and save the final image and the recipe.

        The recipe records the iterations that made the final image, which are fewer than
        `settings` asks for when the dream was stopped early, so it dreams this very image.
        """
        if self._last is None:
            message = "A dream needs at least one step to be saved."
            raise RuntimeError(message)
        self._end_input()
        if self._encoder.wait() != 0:
            raise RuntimeError(self._encoding_failed())
        Image.fromarray(self._last.frame.numpy()).save(self._paths.image)
        made = settings.model_copy(update={"iterations": self._last.iteration + 1})
        recipe = Recipe(settings=made, width=width, height=height, final_loss=self._last.loss)
        self._paths.recipe.write_text(
            recipe.model_dump_json(by_alias=True, indent=JSON_INDENT), encoding="utf-8"
        )
        return self._paths

    def _end_input(self) -> None:
        """Close ffmpeg's input, so it finishes the video."""
        try:
            self._stdin.close()
        except OSError as error:
            # Frames were still waiting in the pipe, and ffmpeg had stopped reading them.
            raise RuntimeError(self._encoding_failed()) from error

    def _encoding_failed(self) -> str:
        """Why the video could not be made, once ffmpeg has stopped and logged its reason."""
        code = self._encoder.wait()
        return f"ffmpeg could not encode {self._paths.video} (exit code {code})."

"""What the desktop Atelier and the engine say to each other, one JSON object per line.

The Atelier writes requests to the engine's standard input; the engine answers with
events on its standard output. Every message has a `type`, and the ones about a dream
carry the `id` the Atelier gave it. Field names are camelCase, like every JSON the
engine writes.
"""

from enum import StrEnum
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter
from pydantic.alias_generators import to_camel

from hypnagogia_engine.dreaming.quality import QUALITIES, Quality, QualityPreset
from hypnagogia_engine.dreaming.settings import (
    DEFAULT_CUT_POWER,
    DEFAULT_CUTOUTS,
    DEFAULT_ITERATIONS,
    DEFAULT_SIDE,
    DEFAULT_STEP_SIZE,
    MAX_CUT_POWER,
    MAX_CUTOUTS,
    MAX_ITERATIONS,
    MAX_SIDE,
    MAX_STEP_SIZE,
    MIN_CUTOUTS,
    MIN_ITERATIONS,
    MIN_SIDE,
    DreamSettings,
)


class _Message(BaseModel):
    model_config = ConfigDict(frozen=True, alias_generator=to_camel, validate_by_name=True)


# Requests, from the Atelier.


class DreamRequest(_Message):
    """Dream these settings into this folder.

    The id must not be one of a dream still waiting or under way; once a dream has ended,
    its id may be used again.
    """

    type: Literal["dream"] = "dream"
    id: str
    settings: DreamSettings
    folder: Path


class CancelRequest(_Message):
    """Stop a dream, whether it is waiting or under way, and keep none of it."""

    type: Literal["cancel"] = "cancel"
    id: str


type Request = Annotated[DreamRequest | CancelRequest, Field(discriminator="type")]
REQUEST: TypeAdapter[Request] = TypeAdapter(Request)


# Events, from the engine.


class DeviceKind(StrEnum):
    """What the engine dreams on."""

    CUDA = "cuda"
    MPS = "mps"
    CPU = "cpu"


class Device(_Message):
    """The processor dreams run on, and how much memory it has, when that is known."""

    kind: DeviceKind
    name: str
    memory_bytes: int | None


class Bounds(_Message):
    """The values a whole-number setting may take, and the one it takes by default."""

    minimum: int
    maximum: int
    default: int


class Guide(_Message):
    """What a dream's settings default to and may range over, so the Atelier offers the same."""

    side: Bounds
    iterations: Bounds
    cutouts: Bounds
    step_size: float
    max_step_size: float
    cut_power: float
    max_cut_power: float
    # Text2Art's qualities, from quickest to finest.
    qualities: dict[Quality, QualityPreset]


GUIDE = Guide(
    side=Bounds(minimum=MIN_SIDE, maximum=MAX_SIDE, default=DEFAULT_SIDE),
    iterations=Bounds(minimum=MIN_ITERATIONS, maximum=MAX_ITERATIONS, default=DEFAULT_ITERATIONS),
    cutouts=Bounds(minimum=MIN_CUTOUTS, maximum=MAX_CUTOUTS, default=DEFAULT_CUTOUTS),
    step_size=DEFAULT_STEP_SIZE,
    max_step_size=MAX_STEP_SIZE,
    cut_power=DEFAULT_CUT_POWER,
    max_cut_power=MAX_CUT_POWER,
    qualities=QUALITIES,
)


class ReadyEvent(_Message):
    """The engine has started and is waiting for requests."""

    type: Literal["ready"] = "ready"
    device: Device
    guide: Guide = GUIDE


class DownloadEvent(_Message):
    """A model the dream needs is being downloaded, once, before it starts."""

    type: Literal["download"] = "download"
    id: str
    done_bytes: int
    total_bytes: int


class StartedEvent(_Message):
    """The models are loaded and the dream is under way."""

    type: Literal["started"] = "started"
    id: str
    seed: int
    width: int
    height: int
    iterations: int


class StepEvent(_Message):
    """One iteration of a dream, with the image as it stands."""

    type: Literal["step"] = "step"
    id: str
    iteration: int
    loss: float
    # A JPEG data URL, ready for an <img>.
    preview: str


class DoneEvent(_Message):
    """A dream is finished and saved."""

    type: Literal["done"] = "done"
    id: str
    image: Path
    video: Path
    recipe: Path


class CancelledEvent(_Message):
    """A dream was stopped as asked, and its files removed."""

    type: Literal["cancelled"] = "cancelled"
    id: str


class FailureReason(StrEnum):
    """Why a request failed: memory is worth telling apart, as smaller settings may fit."""

    MEMORY = "memory"
    REQUEST = "request"
    ERROR = "error"


class FailedEvent(_Message):
    """A request could not be carried out."""

    type: Literal["failed"] = "failed"
    # None when the request was too broken to read its id.
    id: str | None
    reason: FailureReason
    message: str


type Event = (
    ReadyEvent | DownloadEvent | StartedEvent | StepEvent | DoneEvent | CancelledEvent | FailedEvent
)

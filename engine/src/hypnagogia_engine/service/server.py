"""The engine as a service: it reads requests, dreams them one at a time, and reports.

A reader thread takes requests as they arrive, so a dream can be cancelled while it is
being dreamed; dreams themselves run on the calling thread, in the order they were asked
for. When the requests end (the Atelier closed), the service finishes and returns.
"""

import base64
import io
import json
import logging
import platform
import threading
from collections import deque
from collections.abc import Iterable
from pathlib import Path
from typing import Protocol, TextIO

import torch
from PIL import Image
from pydantic import ValidationError

from hypnagogia_engine.dreaming.dreamer import Dream, DreamStep
from hypnagogia_engine.dreaming.settings import DreamSettings
from hypnagogia_engine.recording import IMAGE_NAME, RECIPE_NAME, VIDEO_NAME, Recorder
from hypnagogia_engine.service.messages import (
    REQUEST,
    CancelledEvent,
    CancelRequest,
    Device,
    DeviceKind,
    DoneEvent,
    DownloadEvent,
    DreamRequest,
    Event,
    FailedEvent,
    FailureReason,
    ReadyEvent,
    StartedEvent,
    StepEvent,
)

# Previews only need to look right on screen; JPEG keeps each event small.
PREVIEW_FORMAT = "JPEG"
PREVIEW_QUALITY = 85
PREVIEW_DATA_URL = "data:image/jpeg;base64,"
MEMORY_MESSAGE = "This dream needs more memory than the graphics card has."

# Standard error is the service's log: a failure's traceback goes there, while the event
# that reports it carries its message.
_logger = logging.getLogger(__name__)


class CancelledDownloadError(Exception):
    """The dream a model was being downloaded for was cancelled, so the download stops.

    What was downloaded stays: the next dream that needs the model resumes from there.
    """


class Dreams(Protocol):
    """Whatever dreams: the engine's `Dreamer`, or a stand-in in tests."""

    def dream(self, settings: DreamSettings) -> Dream:
        """Start a dream; its steps are computed as they are read."""
        ...


def describe(device: torch.device) -> Device:
    """What a device is called and how much memory it has, for the Atelier to show."""
    if device.type == DeviceKind.CUDA:
        properties = torch.cuda.get_device_properties(device)
        return Device(
            kind=DeviceKind.CUDA, name=properties.name, memory_bytes=properties.total_memory
        )
    if device.type == DeviceKind.MPS:
        # Apple's GPUs share the machine's memory, so there is no amount of their own.
        return Device(kind=DeviceKind.MPS, name="Apple GPU", memory_bytes=None)
    return Device(
        kind=DeviceKind.CPU, name=platform.processor() or platform.machine(), memory_bytes=None
    )


def preview(step: DreamStep) -> str:
    """A step's image as a data URL."""
    buffer = io.BytesIO()
    Image.fromarray(step.frame.numpy()).save(buffer, PREVIEW_FORMAT, quality=PREVIEW_QUALITY)
    return PREVIEW_DATA_URL + base64.b64encode(buffer.getvalue()).decode("ascii")


class _Queue:
    """The dreams waiting their turn, the one under way, and which of them were cancelled."""

    def __init__(self) -> None:
        self._waiting: deque[DreamRequest] = deque()
        self._running: str | None = None
        self._cancelled: set[str] = set()
        self._closed = False
        self._changed = threading.Condition()

    def put(self, request: DreamRequest) -> bool:
        """Queue a dream; False if a dream with its id is already waiting or under way."""
        with self._changed:
            if self._holds(request.id):
                return False
            self._waiting.append(request)
            self._changed.notify()
            return True

    def cancel(self, dream_id: str) -> None:
        """Cancel a dream that is waiting or under way; one that has ended has nothing left."""
        with self._changed:
            if self._holds(dream_id):
                self._cancelled.add(dream_id)

    def close(self) -> None:
        with self._changed:
            self._closed = True
            self._changed.notify()

    def is_cancelled(self, dream_id: str) -> bool:
        with self._changed:
            return dream_id in self._cancelled

    @property
    def running(self) -> str | None:
        """The id of the dream under way, if one is."""
        with self._changed:
            return self._running

    def next(self) -> DreamRequest | None:
        """The next dream, waiting for one; None once requests have ended and none is left."""
        with self._changed:
            self._changed.wait_for(lambda: self._waiting or self._closed)
            if not self._waiting:
                return None
            request = self._waiting.popleft()
            self._running = request.id
            return request

    def finish(self, dream_id: str) -> None:
        """Forget a dream once it has been served, so its id can be asked for again."""
        with self._changed:
            self._running = None
            self._cancelled.discard(dream_id)

    def _holds(self, dream_id: str) -> bool:
        """Whether a dream with this id is waiting or under way; the caller holds the lock."""
        return dream_id == self._running or any(request.id == dream_id for request in self._waiting)


class Server:
    """Answers one Atelier's requests on one stream of events."""

    def __init__(self, events: TextIO) -> None:
        self._events = events
        self._writing = threading.Lock()
        self._queue = _Queue()

    def send(self, event: Event) -> None:
        """Write one event, whole, on its own line."""
        line = event.model_dump_json(by_alias=True) + "\n"
        with self._writing:
            self._events.write(line)
            self._events.flush()

    def report_download(self, done: int, total: int) -> None:
        """Pass a model download's progress on, for the dream that needs the model.

        Raises `CancelledDownloadError` once that dream is cancelled: a model can take
        gigabytes, and a dream let go should not wait for them.
        """
        dream_id = self._queue.running
        if dream_id is None:
            return
        if self._queue.is_cancelled(dream_id):
            raise CancelledDownloadError
        self.send(DownloadEvent(id=dream_id, done_bytes=done, total_bytes=total))

    def run(self, requests: Iterable[bytes], dreams: Dreams, device: Device) -> None:
        """Serve requests, one JSON object per line, until they end."""
        self.send(ReadyEvent(device=device))
        reader = threading.Thread(target=self._read, args=(requests,), name="requests", daemon=True)
        reader.start()
        while (request := self._queue.next()) is not None:
            try:
                self._serve(request, dreams)
            finally:
                self._queue.finish(request.id)

    def _read(self, requests: Iterable[bytes]) -> None:
        # Lines stay bytes until they are validated, so one that is not UTF-8 fails on its
        # own, as a broken request, instead of ending the stream.
        try:
            for line in requests:
                if line.strip():
                    self._accept(line)
        except OSError as error:
            _logger.exception("Could not read the requests")
            message = f"The engine could not read its requests and takes no new ones: {error}"
            self.send(FailedEvent(id=None, reason=FailureReason.ERROR, message=message))
        finally:
            # However the requests ended, the dreams already asked for are still served.
            self._queue.close()

    def _accept(self, line: bytes) -> None:
        try:
            request = REQUEST.validate_json(line)
        except ValidationError as error:
            self.send(
                FailedEvent(id=_id_of(line), reason=FailureReason.REQUEST, message=str(error))
            )
            return
        match request:
            case DreamRequest():
                if not self._queue.put(request):
                    message = f"A dream with the id {request.id!r} is already waiting or under way."
                    self.send(
                        FailedEvent(id=request.id, reason=FailureReason.REQUEST, message=message)
                    )
            case CancelRequest():
                self._queue.cancel(request.id)

    def _serve(self, request: DreamRequest, dreams: Dreams) -> None:
        if self._queue.is_cancelled(request.id):
            self.send(CancelledEvent(id=request.id))
            return
        ran_out = False
        try:
            self._dream(request, dreams)
        except CancelledDownloadError:
            self._discard(request)
            self.send(CancelledEvent(id=request.id))
        except torch.OutOfMemoryError:
            ran_out = True
        except Exception as error:
            # Any failure ends this dream, never the service: the Atelier hears why, the log
            # keeps the traceback, and the next dream is served.
            _logger.exception("Dream %s failed", request.id)
            self._discard(request)
            message = f"{type(error).__name__}: {error}"
            self.send(FailedEvent(id=request.id, reason=FailureReason.ERROR, message=message))
        if ran_out:
            # Free what the dream took, so a smaller one can follow. Only after the except
            # clause: until it ends, the exception keeps the dream's tensors alive (PyTorch
            # FAQ, "My out of memory exception handler can't allocate memory").
            torch.cuda.empty_cache()
            self._discard(request)
            self.send(
                FailedEvent(id=request.id, reason=FailureReason.MEMORY, message=MEMORY_MESSAGE)
            )

    def _dream(self, request: DreamRequest, dreams: Dreams) -> None:
        settings = request.settings
        dream = dreams.dream(settings)
        # Loading the models can take a while; a dream cancelled meanwhile never starts.
        if self._queue.is_cancelled(request.id):
            self.send(CancelledEvent(id=request.id))
            return
        self.send(
            StartedEvent(
                id=request.id,
                seed=dream.seed,
                width=dream.width,
                height=dream.height,
                iterations=settings.iterations,
            )
        )
        with Recorder(request.folder, dream.width, dream.height, settings.iterations) as recorder:
            for step in dream.steps:
                if self._queue.is_cancelled(request.id):
                    break
                recorder.add(step)
                self.send(
                    StepEvent(
                        id=request.id,
                        iteration=step.iteration,
                        loss=step.loss,
                        preview=preview(step),
                    )
                )
            cancelled = self._queue.is_cancelled(request.id)
            if not cancelled:
                recording = recorder.finish(
                    settings.model_copy(update={"seed": dream.seed}), dream.width, dream.height
                )
        if cancelled:
            self._discard(request)
            self.send(CancelledEvent(id=request.id))
            return
        self.send(
            DoneEvent(
                id=request.id,
                image=recording.image,
                video=recording.video,
                recipe=recording.recipe,
            )
        )

    def _discard(self, request: DreamRequest) -> None:
        """Remove what a dream that is not kept wrote; a file left behind is logged."""
        try:
            _discard(request.folder)
        except OSError:
            _logger.exception("Could not remove the files of dream %s", request.id)


def _id_of(line: bytes) -> str | None:
    """The id of a request that failed to validate, when it has a readable one."""
    try:
        message = json.loads(line)
    except ValueError:
        # Not JSON, or not even text (`UnicodeDecodeError`): there is no id to read.
        return None
    dream_id = message.get("id") if isinstance(message, dict) else None
    return dream_id if isinstance(dream_id, str) else None


def _discard(folder: Path) -> None:
    """Remove what a dream wrote, then its folder if nothing else is in it."""
    if not folder.is_dir():
        # The dream ended before its folder was made.
        return
    for name in (VIDEO_NAME, IMAGE_NAME, RECIPE_NAME):
        (folder / name).unlink(missing_ok=True)
    if not any(folder.iterdir()):
        folder.rmdir()

"""The engine as a service: it reads requests, dreams them one at a time, and reports.

A reader thread takes requests as they arrive, so a dream can be cancelled while it is
being dreamed; dreams themselves run on the calling thread, in the order they were asked
for. When the requests end (the Atelier closed), the service finishes and returns.
"""

import base64
import io
import json
import platform
import threading
from collections import deque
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
    """The dreams waiting their turn, and which ones were cancelled."""

    def __init__(self) -> None:
        self._waiting: deque[DreamRequest] = deque()
        self._cancelled: set[str] = set()
        self._closed = False
        self._changed = threading.Condition()

    def put(self, request: DreamRequest) -> None:
        with self._changed:
            self._waiting.append(request)
            self._changed.notify()

    def cancel(self, dream_id: str) -> None:
        with self._changed:
            self._cancelled.add(dream_id)

    def close(self) -> None:
        with self._changed:
            self._closed = True
            self._changed.notify()

    def is_cancelled(self, dream_id: str) -> bool:
        with self._changed:
            return dream_id in self._cancelled

    def next(self) -> DreamRequest | None:
        """The next dream, waiting for one; None once requests have ended and none is left."""
        with self._changed:
            self._changed.wait_for(lambda: self._waiting or self._closed)
            return self._waiting.popleft() if self._waiting else None


class Server:
    """Answers one Atelier's requests on one stream of events."""

    def __init__(self, events: TextIO) -> None:
        self._events = events
        self._writing = threading.Lock()
        self._queue = _Queue()
        self._current: str | None = None

    def send(self, event: Event) -> None:
        """Write one event, whole, on its own line."""
        line = event.model_dump_json(by_alias=True) + "\n"
        with self._writing:
            self._events.write(line)
            self._events.flush()

    def report_download(self, done: int, total: int) -> None:
        """Pass a model download's progress on, for the dream that needs the model."""
        if self._current is not None:
            self.send(DownloadEvent(id=self._current, done_bytes=done, total_bytes=total))

    def run(self, requests: TextIO, dreams: Dreams, device: Device) -> None:
        """Serve until the requests end."""
        self.send(ReadyEvent(device=device))
        reader = threading.Thread(target=self._read, args=(requests,), name="requests", daemon=True)
        reader.start()
        while (request := self._queue.next()) is not None:
            self._serve(request, dreams)

    def _read(self, requests: TextIO) -> None:
        for line in requests:
            if line.strip():
                self._accept(line)
        self._queue.close()

    def _accept(self, line: str) -> None:
        try:
            request = REQUEST.validate_json(line)
        except ValidationError as error:
            self.send(
                FailedEvent(id=_id_of(line), reason=FailureReason.REQUEST, message=str(error))
            )
            return
        match request:
            case DreamRequest():
                self._queue.put(request)
            case CancelRequest():
                self._queue.cancel(request.id)

    def _serve(self, request: DreamRequest, dreams: Dreams) -> None:
        if self._queue.is_cancelled(request.id):
            self.send(CancelledEvent(id=request.id))
            return
        self._current = request.id
        ran_out = False
        try:
            self._dream(request, dreams)
        except torch.OutOfMemoryError:
            ran_out = True
        except (OSError, RuntimeError, ValueError) as error:
            self.send(FailedEvent(id=request.id, reason=FailureReason.ERROR, message=str(error)))
        finally:
            self._current = None
        if ran_out:
            # Free what the dream took, so a smaller one can follow. Only after the except
            # clause: until it ends, the exception keeps the dream's tensors alive (PyTorch
            # FAQ, "My out of memory exception handler can't allocate memory").
            torch.cuda.empty_cache()
            self.send(
                FailedEvent(
                    id=request.id,
                    reason=FailureReason.MEMORY,
                    message="This dream needs more memory than the graphics card has.",
                )
            )

    def _dream(self, request: DreamRequest, dreams: Dreams) -> None:
        settings = request.settings
        dream = dreams.dream(settings)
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
            _discard(request.folder)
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


def _id_of(line: str) -> str | None:
    """The id of a request that failed to validate, when it has a readable one."""
    try:
        message = json.loads(line)
    except json.JSONDecodeError:
        return None
    dream_id = message.get("id") if isinstance(message, dict) else None
    return dream_id if isinstance(dream_id, str) else None


def _discard(folder: Path) -> None:
    """Remove what a cancelled dream wrote, then its folder if nothing else is in it."""
    for name in (VIDEO_NAME, IMAGE_NAME, RECIPE_NAME):
        (folder / name).unlink(missing_ok=True)
    if not any(folder.iterdir()):
        folder.rmdir()

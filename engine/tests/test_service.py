import io
import json
import threading
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
import torch

from hypnagogia_engine.catalog import UnknownModelError
from hypnagogia_engine.dreaming.dreamer import Dream, DreamStep
from hypnagogia_engine.dreaming.settings import DEFAULT_ITERATIONS, MAX_STEP_SIZE, DreamSettings
from hypnagogia_engine.service.messages import Device, DeviceKind
from hypnagogia_engine.service.server import Server

WIDTH, HEIGHT, ITERATIONS, SEED = 128, 64, 4, 7
DEVICE = Device(kind=DeviceKind.CPU, name="test", memory_bytes=None)
# Long enough for any machine, short enough that a broken test fails instead of hanging.
WAIT_SECONDS = 10
# The steps a dream that fails midway dreams first.
STEPS_BEFORE_FAILING = 2
# The chunks a model is downloaded in, in the test that cancels its dream meanwhile.
DOWNLOAD_CHUNKS = 3


class FakeDreams:
    """Dreams flat grey frames, so the service can be tested without models."""

    def __init__(
        self,
        *,
        fail_with: BaseException | None = None,
        fail_after: int | None = None,
        gate: threading.Event | None = None,
        loading: dict[str, threading.Event] | None = None,
    ) -> None:
        """Fail with `fail_with` while loading, or after `fail_after` steps.

        A dream waits for `gate` while it loads its models, and sets the event `loading`
        holds for its prompt as it begins to.
        """
        self._fail_with = fail_with
        self._fail_after = fail_after
        self._gate = gate
        self._loading = loading or {}

    def dream(self, settings: DreamSettings) -> Dream:
        loading = self._loading.get(settings.prompts[0].text)
        if loading is not None:
            loading.set()
        if self._gate is not None:
            assert self._gate.wait(WAIT_SECONDS)
        if self._fail_with is not None and self._fail_after is None:
            raise self._fail_with
        return Dream(seed=SEED, width=WIDTH, height=HEIGHT, steps=self._steps(settings))

    def _steps(self, settings: DreamSettings) -> Iterator[DreamStep]:
        for iteration in range(settings.iterations):
            if self._fail_with is not None and iteration == self._fail_after:
                raise self._fail_with
            frame = torch.full((HEIGHT, WIDTH, 3), iteration, dtype=torch.uint8)
            yield DreamStep(iteration=iteration, loss=1.0, frame=frame)


def dream_request(dream_id: str, folder: Path) -> dict[str, Any]:
    return {
        "type": "dream",
        "id": dream_id,
        "folder": str(folder),
        "settings": {
            "prompts": [prompt_of(dream_id)],
            "vqgan": "imagenet-16384",
            "perceptors": ["vit-b-32"],
            "width": WIDTH,
            "height": HEIGHT,
            "iterations": ITERATIONS,
        },
    }


def prompt_of(dream_id: str) -> str:
    return f"dream {dream_id}"


def cancel_request(dream_id: str) -> dict[str, Any]:
    return {"type": "cancel", "id": dream_id}


def line(request: dict[str, Any] | str | bytes) -> bytes:
    if isinstance(request, bytes):
        return request + b"\n"
    text = request if isinstance(request, str) else json.dumps(request)
    return text.encode() + b"\n"


def lines(*requests: dict[str, Any] | str | bytes) -> list[bytes]:
    return [line(request) for request in requests]


def then_open(gate: threading.Event, *requests: dict[str, Any]) -> Iterator[bytes]:
    """The requests, then `gate` opened, so a dream behind it starts once all are read."""
    yield from lines(*requests)
    gate.set()


def serve(requests: Iterable[bytes], dreams: FakeDreams) -> list[dict[str, Any]]:
    events = io.StringIO()
    Server(events).run(requests, dreams, DEVICE)
    return [json.loads(event) for event in events.getvalue().splitlines()]


def of(dream_id: str, events: list[dict[str, Any]]) -> list[str]:
    """The types of the events about one dream, in order."""
    return [event["type"] for event in events if event.get("id") == dream_id]


def test_dreams_a_request_and_reports_every_step(tmp_path: Path) -> None:
    events = serve(lines(dream_request("a", tmp_path / "a")), FakeDreams())

    assert [event["type"] for event in events] == [
        "ready",
        "started",
        *["step"] * ITERATIONS,
        "done",
    ]
    assert events[0]["device"] == {"kind": "cpu", "name": "test", "memoryBytes": None}
    assert events[0]["guide"]["iterations"]["default"] == DEFAULT_ITERATIONS
    assert events[0]["guide"]["maxStepSize"] == MAX_STEP_SIZE
    assert events[0]["guide"]["qualities"]["fine"]["perceptors"] == ["rn50", "vit-b-32", "vit-b-16"]
    assert events[1] == {
        "type": "started",
        "id": "a",
        "seed": SEED,
        "width": WIDTH,
        "height": HEIGHT,
        "iterations": ITERATIONS,
    }
    assert events[2]["preview"].startswith("data:image/jpeg;base64,")
    done = events[-1]
    for kind in ("image", "video", "recipe"):
        assert Path(done[kind]).is_file()
    recipe = json.loads(Path(done["recipe"]).read_text(encoding="utf-8"))
    assert recipe["settings"]["seed"] == SEED


def test_a_dream_cancelled_before_its_turn_never_starts(tmp_path: Path) -> None:
    events = serve(lines(dream_request("a", tmp_path / "a"), cancel_request("a")), FakeDreams())

    # The cancel may be read before or during the dream; either way none of it is kept.
    assert events[-1] == {"type": "cancelled", "id": "a"}
    assert not (tmp_path / "a").exists()


def test_a_dream_cancelled_while_its_models_load_never_starts(tmp_path: Path) -> None:
    gate = threading.Event()
    requests = then_open(gate, dream_request("a", tmp_path / "a"), cancel_request("a"))

    events = serve(requests, FakeDreams(gate=gate))

    assert of("a", events) == ["cancelled"]
    assert not (tmp_path / "a").exists()


class DownloadingDreams(FakeDreams):
    """Downloads a model in chunks before dreaming, reporting each as the engine's store does.

    After the first chunk it waits for `go_on`, and sets `reported` to say it got there.
    """

    def __init__(self, server: Server, reported: threading.Event, go_on: threading.Event) -> None:
        super().__init__()
        self.chunks: list[int] = []
        self._server = server
        self._reported = reported
        self._go_on = go_on

    def dream(self, settings: DreamSettings) -> Dream:
        for done in range(1, DOWNLOAD_CHUNKS + 1):
            self._server.report_download(done, DOWNLOAD_CHUNKS)
            self.chunks.append(done)
            if done == 1:
                self._reported.set()
                assert self._go_on.wait(WAIT_SECONDS)
        return super().dream(settings)


def test_a_dream_cancelled_while_a_model_downloads_stops_the_download(tmp_path: Path) -> None:
    reported = threading.Event()
    cancel_read = threading.Event()

    def requests() -> Iterator[bytes]:
        yield line(dream_request("a", tmp_path / "a"))
        assert reported.wait(WAIT_SECONDS)
        yield line(cancel_request("a"))
        # The reader asks for the next line only once it has taken the cancel in.
        cancel_read.set()

    events = io.StringIO()
    server = Server(events)
    dreams = DownloadingDreams(server, reported, cancel_read)
    server.run(requests(), dreams, DEVICE)

    sent = [json.loads(event) for event in events.getvalue().splitlines()]
    assert of("a", sent) == ["download", "cancelled"]
    assert dreams.chunks == [1]
    assert not (tmp_path / "a").exists()


def test_an_id_can_be_dreamed_again_once_its_dream_ended(tmp_path: Path) -> None:
    gate = threading.Event()
    loading = {prompt_of("b"): threading.Event()}

    def requests() -> Iterator[bytes]:
        yield from then_open(gate, dream_request("a", tmp_path / "a"), cancel_request("a"))
        yield line(dream_request("b", tmp_path / "b"))
        # Dreams are served in order, so once "b" loads, the cancelled "a" has ended.
        assert loading[prompt_of("b")].wait(WAIT_SECONDS)
        yield line(dream_request("a", tmp_path / "a again"))

    events = serve(requests(), FakeDreams(gate=gate, loading=loading))

    assert of("a", events) == ["cancelled", "started", *["step"] * ITERATIONS, "done"]
    assert (tmp_path / "a again").is_dir()


def test_refuses_a_dream_whose_id_is_already_waiting_or_under_way(tmp_path: Path) -> None:
    gate = threading.Event()
    requests = then_open(
        gate, dream_request("a", tmp_path / "a"), dream_request("a", tmp_path / "other")
    )

    events = serve(requests, FakeDreams(gate=gate))

    refused = next(event for event in events if event["type"] == "failed")
    assert (refused["id"], refused["reason"]) == ("a", "request")
    assert events[-1]["type"] == "done"
    assert not (tmp_path / "other").exists()


def test_reports_a_broken_request_and_carries_on(tmp_path: Path) -> None:
    events = serve(
        lines(
            {"type": "dream", "id": "broken"},
            "not json",
            b'{"type": "cancel", "id": "\xff"}',
            dream_request("a", tmp_path / "a"),
        ),
        FakeDreams(),
    )

    failures = [event for event in events if event["type"] == "failed"]
    assert [(failure["id"], failure["reason"]) for failure in failures] == [
        ("broken", "request"),
        (None, "request"),
        (None, "request"),
    ]
    assert events[-1]["type"] == "done"


def test_reports_requests_that_can_no_longer_be_read_and_serves_the_rest(tmp_path: Path) -> None:
    def requests() -> Iterator[bytes]:
        yield line(dream_request("a", tmp_path / "a"))
        message = "standard input is gone"
        raise OSError(message)

    events = serve(requests(), FakeDreams())

    stopped = next(event for event in events if event["type"] == "failed")
    assert (stopped["id"], stopped["reason"]) == (None, "error")
    assert "standard input is gone" in stopped["message"]
    assert of("a", events)[-1] == "done"


@pytest.mark.parametrize(
    ("error", "reason", "message"),
    [
        (torch.OutOfMemoryError("out of memory"), "memory", "more memory"),
        (RuntimeError("broken"), "error", "RuntimeError: broken"),
        (httpx.ConnectError("offline"), "error", "ConnectError: offline"),
        (UnknownModelError("no such model"), "error", "UnknownModelError: no such model"),
    ],
)
def test_reports_a_dream_that_fails_and_serves_the_next(
    tmp_path: Path, error: BaseException, reason: str, message: str
) -> None:
    events = serve(
        lines(dream_request("a", tmp_path / "a"), dream_request("b", tmp_path / "b")),
        FakeDreams(fail_with=error),
    )

    for dream_id in ("a", "b"):
        failed = next(event for event in events if event.get("id") == dream_id)
        assert failed["type"] == "failed"
        assert failed["reason"] == reason
        assert message in failed["message"]


@pytest.mark.parametrize("error", [torch.OutOfMemoryError("out of memory"), RuntimeError("broken")])
def test_a_dream_that_fails_midway_keeps_no_files(tmp_path: Path, error: BaseException) -> None:
    folder = tmp_path / "a"
    events = serve(
        lines(dream_request("a", folder)),
        FakeDreams(fail_with=error, fail_after=STEPS_BEFORE_FAILING),
    )

    assert of("a", events) == ["started", *["step"] * STEPS_BEFORE_FAILING, "failed"]
    assert not folder.exists()

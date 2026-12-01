import io
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import torch

from hypnagogia_engine.dreaming.dreamer import Dream, DreamStep
from hypnagogia_engine.dreaming.settings import DEFAULT_ITERATIONS, DreamSettings
from hypnagogia_engine.service.messages import Device, DeviceKind
from hypnagogia_engine.service.server import Server

WIDTH, HEIGHT, ITERATIONS, SEED = 128, 64, 4, 7
DEVICE = Device(kind=DeviceKind.CPU, name="test", memory_bytes=None)


class FakeDreams:
    """Dreams flat grey frames, so the service can be tested without models."""

    def __init__(self, *, fail_with: BaseException | None = None) -> None:
        self._fail_with = fail_with

    def dream(self, settings: DreamSettings) -> Dream:
        if self._fail_with is not None:
            raise self._fail_with
        return Dream(seed=SEED, width=WIDTH, height=HEIGHT, steps=self._steps(settings))

    def _steps(self, settings: DreamSettings) -> Iterator[DreamStep]:
        for iteration in range(settings.iterations):
            frame = torch.full((HEIGHT, WIDTH, 3), iteration, dtype=torch.uint8)
            yield DreamStep(iteration=iteration, loss=1.0, frame=frame)


def dream_request(dream_id: str, folder: Path) -> dict[str, Any]:
    return {
        "type": "dream",
        "id": dream_id,
        "folder": str(folder),
        "settings": {
            "prompts": ["a lighthouse"],
            "vqgan": "imagenet-16384",
            "perceptors": ["vit-b-32"],
            "width": WIDTH,
            "height": HEIGHT,
            "iterations": ITERATIONS,
        },
    }


def serve(requests: list[dict[str, Any] | str], dreams: FakeDreams) -> list[dict[str, Any]]:
    lines = [line if isinstance(line, str) else json.dumps(line) for line in requests]
    events = io.StringIO()
    Server(events).run(io.StringIO("\n".join(lines) + "\n"), dreams, DEVICE)
    return [json.loads(line) for line in events.getvalue().splitlines()]


def test_dreams_a_request_and_reports_every_step(tmp_path: Path) -> None:
    events = serve([dream_request("a", tmp_path / "a")], FakeDreams())

    assert [event["type"] for event in events] == [
        "ready",
        "started",
        *["step"] * ITERATIONS,
        "done",
    ]
    assert events[0]["device"] == {"kind": "cpu", "name": "test", "memoryBytes": None}
    assert events[0]["guide"]["iterations"]["default"] == DEFAULT_ITERATIONS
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
    events = serve(
        [dream_request("a", tmp_path / "a"), {"type": "cancel", "id": "a"}], FakeDreams()
    )

    # The cancel may be read before or during the dream; either way none of it is kept.
    assert events[-1] == {"type": "cancelled", "id": "a"}
    assert not (tmp_path / "a").exists()


def test_reports_a_broken_request_and_carries_on(tmp_path: Path) -> None:
    events = serve(
        [{"type": "dream", "id": "broken"}, "not json", dream_request("a", tmp_path / "a")],
        FakeDreams(),
    )

    failures = [event for event in events if event["type"] == "failed"]
    assert [(failure["id"], failure["reason"]) for failure in failures] == [
        ("broken", "request"),
        (None, "request"),
    ]
    assert events[-1]["type"] == "done"


@pytest.mark.parametrize(
    ("error", "reason"),
    [(torch.OutOfMemoryError("out of memory"), "memory"), (RuntimeError("broken"), "error")],
)
def test_reports_a_dream_that_fails(tmp_path: Path, error: BaseException, reason: str) -> None:
    events = serve([dream_request("a", tmp_path / "a")], FakeDreams(fail_with=error))

    assert events[-1]["type"] == "failed"
    assert events[-1]["id"] == "a"
    assert events[-1]["reason"] == reason

import json
from pathlib import Path

import pytest
import torch
from PIL import Image

from hypnagogia_engine.dreaming.dreamer import DreamStep
from hypnagogia_engine.dreaming.settings import DreamSettings
from hypnagogia_engine.recording import MAX_FPS, MIN_FPS, Recorder, frame_rate

WIDTH, HEIGHT, FRAMES = 32, 16, 12


@pytest.mark.parametrize(("frames", "fps"), [(30, MIN_FPS), (300, 20), (3000, MAX_FPS)])
def test_plays_videos_in_about_fifteen_seconds(frames: int, fps: float) -> None:
    assert frame_rate(frames) == fps


def test_saves_the_video_the_final_image_and_the_recipe(tmp_path: Path) -> None:
    settings = DreamSettings.model_validate(
        {"prompts": ["a lighthouse"], "vqgan": "v", "perceptors": ["p"], "seed": 7}
    )
    with Recorder(tmp_path, WIDTH, HEIGHT, FRAMES) as recorder:
        for iteration in range(FRAMES):
            frame = torch.full((HEIGHT, WIDTH, 3), iteration * 20, dtype=torch.uint8)
            recorder.add(DreamStep(iteration=iteration, loss=1.0 / (iteration + 1), frame=frame))
        recording = recorder.finish(settings, WIDTH, HEIGHT)

    assert recording.video.stat().st_size > 0
    with Image.open(recording.image) as image:
        assert image.size == (WIDTH, HEIGHT)
        assert image.getpixel((0, 0)) == ((FRAMES - 1) * 20,) * 3
    recipe = json.loads(recording.recipe.read_text(encoding="utf-8"))
    assert recipe["settings"]["prompts"] == ["a lighthouse"]
    assert recipe["finalLoss"] == pytest.approx(1.0 / FRAMES)

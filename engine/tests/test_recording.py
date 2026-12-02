import json
from pathlib import Path

import pytest
import torch
from PIL import Image

from hypnagogia_engine.dreaming.dreamer import DreamStep
from hypnagogia_engine.dreaming.settings import DreamSettings
from hypnagogia_engine.recording import MAX_FPS, MIN_FPS, VIDEO_NAME, Recorder, frame_rate

WIDTH, HEIGHT, FRAMES = 32, 16, 12
# More frames than ffmpeg's input pipe holds, so writing them meets an encoder that stopped.
MANY_FRAMES = 1000


def _settings() -> DreamSettings:
    return DreamSettings.model_validate(
        {"prompts": ["a lighthouse"], "vqgan": "v", "perceptors": ["p"], "seed": 7}
    )


def _step(iteration: int) -> DreamStep:
    frame = torch.full((HEIGHT, WIDTH, 3), iteration * 20, dtype=torch.uint8)
    return DreamStep(iteration=iteration, loss=1.0 / (iteration + 1), frame=frame)


@pytest.mark.parametrize(("frames", "fps"), [(30, MIN_FPS), (300, 20), (3000, MAX_FPS)])
def test_plays_videos_in_about_fifteen_seconds(frames: int, fps: float) -> None:
    assert frame_rate(frames) == fps


def test_saves_the_video_the_final_image_and_the_recipe(tmp_path: Path) -> None:
    with Recorder(tmp_path, WIDTH, HEIGHT, FRAMES) as recorder:
        for iteration in range(FRAMES):
            recorder.add(_step(iteration))
        recording = recorder.finish(_settings(), WIDTH, HEIGHT)

    assert recorder.recorded == FRAMES
    assert recording.video.stat().st_size > 0
    with Image.open(recording.image) as image:
        assert image.size == (WIDTH, HEIGHT)
        assert image.getpixel((0, 0)) == ((FRAMES - 1) * 20,) * 3
    recipe = json.loads(recording.recipe.read_text(encoding="utf-8"))
    assert recipe["settings"]["prompts"] == ["a lighthouse"]
    assert recipe["finalLoss"] == pytest.approx(1.0 / FRAMES)


def test_a_dream_stopped_early_records_the_iterations_that_made_its_image(
    tmp_path: Path,
) -> None:
    settings = _settings()
    assert settings.iterations > FRAMES
    with Recorder(tmp_path, WIDTH, HEIGHT, settings.iterations) as recorder:
        for iteration in range(FRAMES):
            recorder.add(_step(iteration))
        recording = recorder.finish(settings, WIDTH, HEIGHT)

    recipe = json.loads(recording.recipe.read_text(encoding="utf-8"))
    assert recipe["settings"]["iterations"] == FRAMES


def test_says_which_video_ffmpeg_could_not_encode(tmp_path: Path) -> None:
    # A folder where the video should go: ffmpeg cannot write it, and stops.
    (tmp_path / VIDEO_NAME).mkdir()
    with pytest.raises(RuntimeError, match="ffmpeg could not encode"):
        _record_many_frames(tmp_path)


def _record_many_frames(folder: Path) -> None:
    with Recorder(folder, WIDTH, HEIGHT, MANY_FRAMES) as recorder:
        for _ in range(MANY_FRAMES):
            recorder.add(_step(0))

import pytest
from pydantic import ValidationError

from hypnagogia_engine.dreaming.prompts import WeightedPrompt
from hypnagogia_engine.dreaming.settings import (
    MAX_SEED,
    MAX_STEP_SIZE,
    MIN_CUTOUTS,
    MIN_ITERATIONS,
    DreamSettings,
)


def _settings(**changes: object) -> DreamSettings:
    fields: dict[str, object] = {"prompts": ("a lighthouse",), "vqgan": "v", "perceptors": ("p",)}
    return DreamSettings.model_validate({**fields, **changes})


def test_reads_prompts_written_in_the_prompt_syntax() -> None:
    assert _settings(prompts=("fog:-0.5",)).prompts == (WeightedPrompt("fog", -0.5),)


def test_round_trips_through_json_in_camel_case() -> None:
    settings = _settings(prompts=("a lighthouse", "fog:-0.5"), step_size=0.05, seed=7)
    saved = settings.model_dump_json(by_alias=True)
    assert '"stepSize":0.05' in saved
    assert '"prompts":["a lighthouse","fog:-0.5"]' in saved
    assert DreamSettings.model_validate_json(saved) == settings


@pytest.mark.parametrize("init_image", [None, "start.png"])
def test_needs_a_prompt_even_with_an_initial_image(init_image: str | None) -> None:
    with pytest.raises(ValidationError, match="at least one prompt"):
        _settings(prompts=(), init_image=init_image)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("width", 8),
        ("iterations", MIN_ITERATIONS - 1),
        ("step_size", 0),
        ("step_size", MAX_STEP_SIZE * 2),
        ("cutouts", MIN_CUTOUTS - 1),
        ("seed", MAX_SEED + 1),
    ],
)
def test_rejects_values_out_of_range(field: str, value: float) -> None:
    with pytest.raises(ValidationError):
        _settings(**{field: value})


def test_several_critics_judge_together_but_each_only_once() -> None:
    assert _settings(perceptors=("rn50", "vit-b-32")).perceptors == ("rn50", "vit-b-32")
    with pytest.raises(ValidationError, match="only once"):
        _settings(perceptors=("rn50", "rn50"))
    with pytest.raises(ValidationError):
        _settings(perceptors=())


def test_reads_version_0_1_recipes_with_a_single_critic() -> None:
    saved = '{"prompts": ["a lighthouse"], "vqgan": "v", "perceptor": "rn50", "seed": 7}'
    assert DreamSettings.model_validate_json(saved).perceptors == ("rn50",)

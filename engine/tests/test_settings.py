import pytest
from pydantic import ValidationError

from hypnagogia_engine.dreaming.prompts import WeightedPrompt
from hypnagogia_engine.dreaming.settings import DreamSettings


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


def test_needs_a_prompt_or_an_initial_image() -> None:
    with pytest.raises(ValidationError, match="at least one prompt"):
        _settings(prompts=())


@pytest.mark.parametrize(
    ("field", "value"), [("width", 8), ("iterations", 0), ("step_size", 0), ("cutouts", 0)]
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

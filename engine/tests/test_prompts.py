import math

import pytest
import torch

from hypnagogia_engine.dreaming.prompts import PromptLoss, WeightedPrompt, parse_prompts


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("a dark forest", WeightedPrompt("a dark forest")),
        ("fog:-0.5", WeightedPrompt("fog", -0.5)),
        ("eyes:2:0.8", WeightedPrompt("eyes", 2.0, 0.8)),
        ("  padded  ", WeightedPrompt("padded")),
    ],
)
def test_parses_text_weight_and_stop(source: str, expected: WeightedPrompt) -> None:
    assert WeightedPrompt.parse(source) == expected


def test_reads_every_prompt_of_a_line() -> None:
    assert parse_prompts("a lighthouse | fog:-0.5 || ") == (
        WeightedPrompt("a lighthouse"),
        WeightedPrompt("fog", -0.5),
    )


@pytest.mark.parametrize("source", ["a lighthouse", "fog:-0.5", "eyes:2:0.8", "glow:1:0.3"])
def test_writes_prompts_back_in_their_syntax(source: str) -> None:
    assert str(WeightedPrompt.parse(source)) == source


@pytest.mark.parametrize(
    "prompt",
    [WeightedPrompt("fog", 0.123456789), WeightedPrompt("eyes", 1e-7, -2.5e10)],
)
def test_writes_numbers_back_exactly(prompt: WeightedPrompt) -> None:
    assert WeightedPrompt.parse(str(prompt)) == prompt


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("Studio Ghibli: a forest", WeightedPrompt("Studio Ghibli: a forest")),
        ("a photo: sunset:0.5", WeightedPrompt("a photo: sunset", 0.5)),
        ("ratio 16:9 sunset", WeightedPrompt("ratio 16:9 sunset")),
        ("a:b:c:2", WeightedPrompt("a:b:c", 2.0)),
    ],
)
def test_a_colon_followed_by_words_is_text(source: str, expected: WeightedPrompt) -> None:
    assert WeightedPrompt.parse(source) == expected


@pytest.mark.parametrize("text", ["a widescreen 16:9", "chapter 1:2", "Studio Ghibli: a forest"])
def test_writes_back_a_text_with_colons_whole(text: str) -> None:
    prompt = WeightedPrompt(text)
    assert WeightedPrompt.parse(str(prompt)) == prompt


def test_never_stops_pulling_by_default() -> None:
    assert WeightedPrompt("x").stop == -math.inf


def test_loss_is_zero_when_the_image_matches_the_prompt() -> None:
    embed = torch.tensor([[1.0, 0.0, 0.0]])
    loss = PromptLoss(embed, weight=1.0, stop=-math.inf)
    assert loss(embed.repeat(4, 1)).item() == pytest.approx(0.0, abs=1e-6)


def test_negative_weights_reward_distance() -> None:
    target = torch.tensor([[1.0, 0.0]])
    far = torch.tensor([[0.0, 1.0]])
    assert PromptLoss(target, weight=-1.0, stop=-math.inf)(far).item() < 0

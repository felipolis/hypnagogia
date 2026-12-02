"""Prompts, and how far an image is from them in CLIP's eyes.

The syntax and the spherical distance come from Katherine Crowson's VQGAN+CLIP notebook
(MIT, see `LICENSES/vqgan-clip.txt`): prompts are separated by `|`, and each may end in
`:weight` and `:stop`, so `a dark forest:1 | fog:-0.5` asks for a forest and steers away
from fog. Only numbers count as a weight or a stop: a colon followed by words is part of the
text, so `Studio Ghibli: a forest` is one prompt (2021's notebooks stopped with an error).
"""

import math
from dataclasses import dataclass
from typing import Annotated

import torch
from pydantic import BeforeValidator, PlainSerializer
from torch import nn
from torch.nn import functional as F  # noqa: N812

from hypnagogia_engine.dreaming.gradients import replace_grad

PROMPT_SEPARATOR = "|"
FIELD_SEPARATOR = ":"
DEFAULT_WEIGHT = 1.0
# Never stop pulling towards the prompt, however close the image gets.
DEFAULT_STOP = -math.inf
# A prompt ends in at most two numbers: its weight, then its stop.
MAX_NUMBERS = 2


@dataclass(frozen=True)
class WeightedPrompt:
    """One prompt: what to aim for, how hard, and how close is close enough.

    A negative weight steers away from the prompt instead.
    """

    text: str
    weight: float = DEFAULT_WEIGHT
    stop: float = DEFAULT_STOP

    @classmethod
    def parse(cls, source: str) -> "WeightedPrompt":
        """Read `text`, `text:weight` or `text:weight:stop`; other colons are text."""
        text, numbers = _trailing_numbers(source)
        weight = numbers[0] if numbers else DEFAULT_WEIGHT
        stop = numbers[1] if len(numbers) > 1 else DEFAULT_STOP
        return cls(text.strip(), weight, stop)

    def __str__(self) -> str:
        """The prompt written back in the syntax `parse` reads."""
        fields = [self.text]
        # A text ending in `:9` would read back as a weight of 9: written with both of its
        # numbers, it reads back whole, since a prompt ends in at most two.
        both = bool(_trailing_numbers(self.text)[1])
        if both or self.weight != DEFAULT_WEIGHT or self.stop != DEFAULT_STOP:
            fields.append(_number(self.weight))
        if both or self.stop != DEFAULT_STOP:
            fields.append(_number(self.stop))
        return FIELD_SEPARATOR.join(fields)


def _trailing_numbers(source: str) -> tuple[str, list[float]]:
    """`source`'s text, and the numbers after its last colons, weight first."""
    text = source
    numbers: list[float] = []
    while len(numbers) < MAX_NUMBERS and FIELD_SEPARATOR in text:
        rest, _, field = text.rpartition(FIELD_SEPARATOR)
        try:
            number = float(field)
        except ValueError:
            break
        numbers.insert(0, number)
        text = rest
    return text, numbers


def _number(value: float) -> str:
    """The shortest text that reads back as exactly `value`: `2`, `-0.5`, `0.123456789`."""
    return str(int(value)) if value.is_integer() else repr(value)


def _from_text(value: object) -> object:
    return WeightedPrompt.parse(value) if isinstance(value, str) else value


PromptField = Annotated[
    WeightedPrompt, BeforeValidator(_from_text), PlainSerializer(str, return_type=str)
]
"""A prompt in a recipe, written in the prompt syntax: `fog:-0.5`."""


def parse_prompts(source: str) -> tuple[WeightedPrompt, ...]:
    """Every prompt in a line such as `a dark forest:1 | fog:-0.5`."""
    parts = (part for part in source.split(PROMPT_SEPARATOR) if part.strip())
    return tuple(WeightedPrompt.parse(part) for part in parts)


class PromptLoss(nn.Module):
    """How far a batch of image embeddings is from one prompt's embedding."""

    embed: torch.Tensor
    weight: torch.Tensor
    stop: torch.Tensor

    def __init__(self, embed: torch.Tensor, weight: float, stop: float) -> None:
        super().__init__()
        self.register_buffer("embed", embed)
        self.register_buffer("weight", torch.as_tensor(weight))
        self.register_buffer("stop", torch.as_tensor(stop))

    def forward(self, image_embeds: torch.Tensor) -> torch.Tensor:
        """The weighted squared great-circle distance, averaged over the batch."""
        images = F.normalize(image_embeds.unsqueeze(1), dim=2)
        targets = F.normalize(self.embed.unsqueeze(0), dim=2)
        distances = images.sub(targets).norm(dim=2).div(2).arcsin().pow(2).mul(2)
        distances = distances * self.weight.sign()
        return (
            self.weight.abs() * replace_grad(distances, torch.maximum(distances, self.stop)).mean()
        )

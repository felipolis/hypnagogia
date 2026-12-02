"""Everything that decides how a dream turns out: its recipe.

The step size, cutouts and cut power default to the values of the 2021 VQGAN+CLIP
notebooks.
"""

from pathlib import Path
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel

from hypnagogia_engine.dreaming.prompts import PromptField

# Measured with the default models on an 8 GB laptop GPU (RTX 5060): 400x400 peaks at
# 6.3 GiB, leaving room for the rest of the system; 256x256 needs 4.2 GiB.
DEFAULT_SIDE = 400
MIN_SIDE = 64
MAX_SIDE = 2048
DEFAULT_ITERATIONS = 300
MIN_ITERATIONS = 1
MAX_ITERATIONS = 5000
DEFAULT_STEP_SIZE = 0.1
MAX_STEP_SIZE = 1.0
DEFAULT_CUTOUTS = 64
MIN_CUTOUTS = 1
MAX_CUTOUTS = 256
DEFAULT_CUT_POWER = 1.0
MAX_CUT_POWER = 10.0
# The largest seed `torch.manual_seed` accepts: an unsigned 64-bit integer.
MAX_SEED = 2**64 - 1

Side = Annotated[int, Field(ge=MIN_SIDE, le=MAX_SIDE)]

# Recipes saved before critics could judge together (version 0.1) name a single one.
SINGLE_PERCEPTOR_FIELD = "perceptor"
PERCEPTORS_FIELD = "perceptors"


class DreamSettings(BaseModel):
    """A dream's recipe: with the same recipe and seed, the same models paint the same image."""

    model_config = ConfigDict(frozen=True, alias_generator=to_camel, validate_by_name=True)

    prompts: tuple[PromptField, ...] = ()
    vqgan: str
    # The CLIP models that judge the dream together, as Text2Art's better qualities did.
    perceptors: tuple[str, ...] = Field(min_length=1)
    width: Side = DEFAULT_SIDE
    height: Side = DEFAULT_SIDE
    iterations: Annotated[int, Field(ge=MIN_ITERATIONS, le=MAX_ITERATIONS)] = DEFAULT_ITERATIONS
    # How far the latents move at each step: the optimizer's learning rate.
    step_size: Annotated[float, Field(gt=0, le=MAX_STEP_SIZE)] = DEFAULT_STEP_SIZE
    cutouts: Annotated[int, Field(ge=MIN_CUTOUTS, le=MAX_CUTOUTS)] = DEFAULT_CUTOUTS
    cut_power: Annotated[float, Field(gt=0, le=MAX_CUT_POWER)] = DEFAULT_CUT_POWER
    # None picks a random seed; the dream reports the one it used.
    seed: Annotated[int, Field(ge=0, le=MAX_SEED)] | None = None
    init_image: Path | None = None
    # How strongly the dream stays close to the initial image.
    init_weight: Annotated[float, Field(ge=0)] = 0.0

    @model_validator(mode="before")
    @classmethod
    def _read_a_single_critic(cls, data: object) -> object:
        """Read a version 0.1 recipe, whose one critic is its `perceptor`."""
        if (
            isinstance(data, dict)
            and SINGLE_PERCEPTOR_FIELD in data
            and PERCEPTORS_FIELD not in data
        ):
            critic = data[SINGLE_PERCEPTOR_FIELD]
            rest = {key: value for key, value in data.items() if key != SINGLE_PERCEPTOR_FIELD}
            return {**rest, PERCEPTORS_FIELD: [critic]}
        return data

    @model_validator(mode="after")
    def _has_a_prompt(self) -> Self:
        # The prompts are all the critics judge by: an initial image only sets where the
        # dream starts, so on its own it leaves nothing to dream towards.
        if not self.prompts:
            message = "A dream needs at least one prompt: an initial image alone cannot steer it."
            raise ValueError(message)
        return self

    @model_validator(mode="after")
    def _judges_once_per_critic(self) -> Self:
        if len(set(self.perceptors)) != len(self.perceptors):
            message = "Each CLIP model can judge a dream only once."
            raise ValueError(message)
        return self

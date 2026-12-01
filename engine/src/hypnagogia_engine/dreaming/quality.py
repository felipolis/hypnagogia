"""The three qualities Text2Art offered, as shortcuts to a dream's critics, steps and cutouts.

Text2Art (2021) asked for a quality, not for models: `clipit`, the library it dreamed with,
turned each quality into the CLIP models that judge together, the iterations and the cutouts.
These are its values; Text2Art called them draft, normal and better.
"""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

# clipit judged 40 cutouts per step at every quality.
QUALITY_CUTOUTS = 40

BYTES_PER_GIB = 1024**3
# The most GPU memory PyTorch reserved for each quality, measured on a Colab T4 with ImageNet
# 16384 at 400x400, the largest shape the Atelier offers (512x288 and 288x512 need slightly
# less). The CLIP models run in half precision, as on every NVIDIA GPU.
SKETCH_MEMORY_GIB = 5.43
NORMAL_MEMORY_GIB = 8.19
FINE_MEMORY_GIB = 10.33


class Quality(StrEnum):
    """How long a dream takes, and how many critics judge it."""

    SKETCH = "sketch"
    NORMAL = "normal"
    FINE = "fine"


class QualityPreset(BaseModel):
    """The settings a quality stands for, and the GPU memory it needs."""

    model_config = ConfigDict(frozen=True, alias_generator=to_camel, validate_by_name=True)

    # The catalog ids of the CLIP models that judge together.
    perceptors: tuple[str, ...] = Field(min_length=1)
    iterations: int
    cutouts: int
    memory_bytes: int


QUALITIES: dict[Quality, QualityPreset] = {
    Quality.SKETCH: QualityPreset(
        perceptors=("vit-b-32",),
        iterations=200,
        cutouts=QUALITY_CUTOUTS,
        memory_bytes=round(SKETCH_MEMORY_GIB * BYTES_PER_GIB),
    ),
    Quality.NORMAL: QualityPreset(
        perceptors=("vit-b-32", "vit-b-16"),
        iterations=350,
        cutouts=QUALITY_CUTOUTS,
        memory_bytes=round(NORMAL_MEMORY_GIB * BYTES_PER_GIB),
    ),
    Quality.FINE: QualityPreset(
        perceptors=("rn50", "vit-b-32", "vit-b-16"),
        iterations=500,
        cutouts=QUALITY_CUTOUTS,
        memory_bytes=round(FINE_MEMORY_GIB * BYTES_PER_GIB),
    ),
}

"""CLIP, the critic: it embeds texts and images in one space, where closeness means likeness.

OpenAI's original weights, pinned in the catalog and downloaded by the model store, are loaded
through OpenCLIP from that file, so OpenCLIP never fetches anything itself. As in the 2021
notebooks, CLIP runs in half precision on an NVIDIA GPU and in full precision elsewhere.
"""

from pathlib import Path
from typing import Protocol, cast

import open_clip
import torch
from torchvision.transforms import Normalize

from hypnagogia_engine.catalog import PerceptorEntry

# The colour statistics CLIP was trained with.
CLIP_MEAN = (0.48145466, 0.4578275, 0.40821073)
CLIP_STD = (0.26862954, 0.26130258, 0.27577711)


class _ClipModel(Protocol):
    """The part of an OpenCLIP model this module calls."""

    visual: torch.nn.Module

    def encode_text(self, text: torch.Tensor) -> torch.Tensor: ...

    def encode_image(self, image: torch.Tensor) -> torch.Tensor: ...


class Perceptor:
    """A CLIP model, ready to score images against prompts."""

    def __init__(self, entry: PerceptorEntry, weights: Path, device: torch.device) -> None:
        precision = "fp16" if device.type == "cuda" else "fp32"
        model = open_clip.create_model(
            entry.architecture,
            # A safetensors file, which holds only tensors and runs no code.
            pretrained=str(weights),
            precision=precision,
            device=device,
            # OpenAI trained every CLIP with QuickGELU; OpenCLIP's configs default to GELU.
            force_quick_gelu=True,
        )
        self._model = cast("_ClipModel", model.eval().requires_grad_(requires_grad=False))
        self._tokenize = open_clip.get_tokenizer(entry.architecture)
        self._dtype = torch.float16 if precision == "fp16" else torch.float32
        self._device = device
        self._normalize = Normalize(CLIP_MEAN, CLIP_STD)
        image_size = model.visual.image_size
        self.input_size = image_size if isinstance(image_size, int) else int(image_size[0])

    def embed_text(self, text: str) -> torch.Tensor:
        """The embedding of a text, `(1, dimensions)`, in full precision."""
        tokens = self._tokenize([text]).to(self._device)
        return self._model.encode_text(tokens).float()

    def embed_images(self, images: torch.Tensor) -> torch.Tensor:
        """The embeddings of `(batch, 3, size, size)` images in [0, 1], in full precision."""
        normalized = self._normalize(images).to(self._dtype)
        return self._model.encode_image(normalized).float()

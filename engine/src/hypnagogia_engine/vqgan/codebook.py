"""The codebooks: the fixed vocabulary of latent vectors every VQGAN image is made of.

Two kinds were published. Most models snap each latent to its nearest code; the Gumbel
model instead scores every code with a projection and picks the best one. Ported from
taming-transformers (MIT, see `LICENSES/taming-transformers.txt`) with the original
attribute names, keeping only what dreaming needs: the codes, and how an encoded image
picks them.
"""

from abc import ABC, abstractmethod

import torch
from torch import nn


class Codebook(nn.Module, ABC):
    """A vocabulary of latent vectors."""

    @property
    @abstractmethod
    def codes(self) -> torch.Tensor:
        """Every code, one per row: `(size, dimensions)`."""

    @property
    def size(self) -> int:
        """How many codes there are."""
        return int(self.codes.shape[0])

    @property
    def dimensions(self) -> int:
        """How long each code is."""
        return int(self.codes.shape[1])

    @abstractmethod
    def nearest(self, latents: torch.Tensor) -> torch.Tensor:
        """The index of the code each latent of `(batch, channels, height, width)` picks."""


class NearestCodebook(Codebook):
    """Snaps each latent to the closest code (taming's `VectorQuantizer2`)."""

    def __init__(self, size: int, dimensions: int) -> None:
        super().__init__()
        self.embedding = nn.Embedding(size, dimensions)

    @property
    def codes(self) -> torch.Tensor:
        """Every code, one per row."""
        return self.embedding.weight

    def nearest(self, latents: torch.Tensor) -> torch.Tensor:
        """The index of the closest code to each latent."""
        flat = latents.movedim(1, -1).reshape(-1, self.dimensions)
        return (
            torch.cdist(flat, self.codes)
            .argmin(dim=-1)
            .reshape(latents.shape[0], *latents.shape[2:])
        )


class GumbelCodebook(Codebook):
    """Scores every code with a projection and picks the best (taming's `GumbelQuantize`).

    While training, the original sampled the pick with Gumbel noise; dreaming only needs
    the most likely code, which is that sampling with the noise taken out.
    """

    def __init__(self, latent_channels: int, size: int, dimensions: int) -> None:
        super().__init__()
        self.proj = nn.Conv2d(latent_channels, size, kernel_size=1)
        self.embed = nn.Embedding(size, dimensions)

    @property
    def codes(self) -> torch.Tensor:
        """Every code, one per row."""
        return self.embed.weight

    def nearest(self, latents: torch.Tensor) -> torch.Tensor:
        """The index of the highest-scoring code for each latent."""
        scores: torch.Tensor = self.proj(latents)
        return scores.argmax(dim=1)

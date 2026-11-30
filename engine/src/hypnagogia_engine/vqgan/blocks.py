"""The building blocks of the VQGAN encoder and decoder.

Ported from taming-transformers (MIT, Copyright (c) 2020 Patrick Esser, Robin Rombach and
Björn Ommer; see `LICENSES/taming-transformers.txt`). Attribute names match the original
modules, so the published checkpoints load into them unchanged. The timestep embedding the
original blocks accept is gone: VQGAN never uses it.
"""

import torch
from torch import nn
from torch.nn import functional as F  # noqa: N812

GROUP_NORM_GROUPS = 32
GROUP_NORM_EPSILON = 1e-6


def normalize(channels: int) -> nn.GroupNorm:
    """Group normalization as every VQGAN block applies it."""
    return nn.GroupNorm(GROUP_NORM_GROUPS, channels, eps=GROUP_NORM_EPSILON, affine=True)


def swish(x: torch.Tensor) -> torch.Tensor:
    """The non-linearity between layers."""
    return x * torch.sigmoid(x)


class Upsample(nn.Module):
    """Doubles the resolution, then smooths it with a convolution."""

    def __init__(self, channels: int) -> None:
        super().__init__()
        self.conv = nn.Conv2d(channels, channels, kernel_size=3, stride=1, padding=1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Upsample `x` by two."""
        larger: torch.Tensor = self.conv(F.interpolate(x, scale_factor=2.0, mode="nearest"))
        return larger


class Downsample(nn.Module):
    """Halves the resolution with a strided convolution."""

    # Pads one pixel on the right and bottom only: a strided convolution needs it asymmetric.
    PADDING = (0, 1, 0, 1)

    def __init__(self, channels: int) -> None:
        super().__init__()
        self.conv = nn.Conv2d(channels, channels, kernel_size=3, stride=2, padding=0)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Downsample `x` by two."""
        smaller: torch.Tensor = self.conv(F.pad(x, self.PADDING, mode="constant", value=0))
        return smaller


class ResnetBlock(nn.Module):
    """Two normalized convolutions with a residual connection."""

    def __init__(self, in_channels: int, out_channels: int, dropout: float) -> None:
        super().__init__()
        self.in_channels = in_channels
        self.out_channels = out_channels
        self.norm1 = normalize(in_channels)
        self.conv1 = nn.Conv2d(in_channels, out_channels, kernel_size=3, stride=1, padding=1)
        self.norm2 = normalize(out_channels)
        self.dropout = nn.Dropout(dropout)
        self.conv2 = nn.Conv2d(out_channels, out_channels, kernel_size=3, stride=1, padding=1)
        # The published models never use the 3x3 shortcut the original also offered.
        self.nin_shortcut = (
            nn.Conv2d(in_channels, out_channels, kernel_size=1, stride=1, padding=0)
            if in_channels != out_channels
            else None
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Apply the block to `x`."""
        h: torch.Tensor = self.conv1(swish(self.norm1(x)))
        h = self.conv2(self.dropout(swish(self.norm2(h))))
        shortcut: torch.Tensor = x if self.nin_shortcut is None else self.nin_shortcut(x)
        return shortcut + h


class AttnBlock(nn.Module):
    """Single-head self-attention over every position of a feature map."""

    def __init__(self, channels: int) -> None:
        super().__init__()
        self.norm = normalize(channels)
        self.q = nn.Conv2d(channels, channels, kernel_size=1, stride=1, padding=0)
        self.k = nn.Conv2d(channels, channels, kernel_size=1, stride=1, padding=0)
        self.v = nn.Conv2d(channels, channels, kernel_size=1, stride=1, padding=0)
        self.proj_out = nn.Conv2d(channels, channels, kernel_size=1, stride=1, padding=0)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Attend over `x` and add the result to it."""
        h: torch.Tensor = self.norm(x)
        batch, channels, height, width = h.shape
        q: torch.Tensor = self.q(h).reshape(batch, channels, height * width).permute(0, 2, 1)
        k: torch.Tensor = self.k(h).reshape(batch, channels, height * width)
        v: torch.Tensor = self.v(h).reshape(batch, channels, height * width)
        weights = torch.softmax(torch.bmm(q, k) * channels**-0.5, dim=2)
        attended = torch.bmm(v, weights.permute(0, 2, 1)).reshape(batch, channels, height, width)
        projected: torch.Tensor = self.proj_out(attended)
        return x + projected

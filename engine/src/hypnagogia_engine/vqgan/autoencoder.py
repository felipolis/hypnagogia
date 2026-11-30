"""The VQGAN encoder, which turns images into latents, and decoder, which paints them back.

Ported from taming-transformers (MIT, see `LICENSES/taming-transformers.txt`), keeping the
original attribute names so published checkpoints load unchanged.
"""

from dataclasses import dataclass

import torch
from torch import nn

from hypnagogia_engine.vqgan.blocks import (
    AttnBlock,
    Downsample,
    ResnetBlock,
    Upsample,
    normalize,
    swish,
)


@dataclass(frozen=True)
class AutoencoderShape:
    """The architecture a checkpoint was trained with, as its `ddconfig` describes it."""

    channels: int
    channel_multipliers: tuple[int, ...]
    res_blocks: int
    attention_resolutions: tuple[int, ...]
    resolution: int
    in_channels: int
    out_channels: int
    z_channels: int
    double_z: bool
    dropout: float

    @property
    def levels(self) -> int:
        """How many resolutions the image goes through."""
        return len(self.channel_multipliers)

    @property
    def downsampling_factor(self) -> int:
        """How many pixels, per side, one latent position stands for."""
        # Each level but the last halves the resolution.
        return 1 << (self.levels - 1)


class _Level(nn.Module):
    """One resolution: residual blocks, each followed by attention where the level has it."""

    def __init__(self, blocks: nn.ModuleList, attn: nn.ModuleList) -> None:
        super().__init__()
        self.block = blocks
        self.attn = attn

    def _blocks(self, x: torch.Tensor) -> torch.Tensor:
        for index, block in enumerate(self.block):
            x = block(x)
            if self.attn:
                x = self.attn[index](x)
        return x


class EncoderLevel(_Level):
    """One resolution of the encoder, ending in downsampling unless it is the last."""

    def __init__(
        self, blocks: nn.ModuleList, attn: nn.ModuleList, downsample: Downsample | None
    ) -> None:
        super().__init__(blocks, attn)
        self.downsample = downsample

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Apply the level to `x`."""
        h = self._blocks(x)
        if self.downsample is None:
            return h
        smaller: torch.Tensor = self.downsample(h)
        return smaller


class DecoderLevel(_Level):
    """One resolution of the decoder, ending in upsampling unless it is the first."""

    def __init__(
        self, blocks: nn.ModuleList, attn: nn.ModuleList, upsample: Upsample | None
    ) -> None:
        super().__init__(blocks, attn)
        self.upsample = upsample

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Apply the level to `x`."""
        h = self._blocks(x)
        if self.upsample is None:
            return h
        larger: torch.Tensor = self.upsample(h)
        return larger


class Middle(nn.Module):
    """The lowest resolution, shared in shape by the encoder and the decoder."""

    def __init__(self, channels: int, dropout: float) -> None:
        super().__init__()
        self.block_1 = ResnetBlock(channels, channels, dropout)
        self.attn_1 = AttnBlock(channels)
        self.block_2 = ResnetBlock(channels, channels, dropout)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Apply the middle blocks to `x`."""
        h: torch.Tensor = self.block_2(self.attn_1(self.block_1(x)))
        return h


class Encoder(nn.Module):
    """Turns an image into a grid of latent vectors."""

    def __init__(self, shape: AutoencoderShape) -> None:
        super().__init__()
        self.conv_in = nn.Conv2d(shape.in_channels, shape.channels, kernel_size=3, padding=1)
        in_multipliers = (1, *shape.channel_multipliers)
        resolution = shape.resolution
        levels = []
        for level, multiplier in enumerate(shape.channel_multipliers):
            channels_in = shape.channels * in_multipliers[level]
            channels_out = shape.channels * multiplier
            blocks = nn.ModuleList()
            attn = nn.ModuleList()
            for _ in range(shape.res_blocks):
                blocks.append(ResnetBlock(channels_in, channels_out, shape.dropout))
                channels_in = channels_out
                if resolution in shape.attention_resolutions:
                    attn.append(AttnBlock(channels_out))
            is_last = level == shape.levels - 1
            levels.append(EncoderLevel(blocks, attn, None if is_last else Downsample(channels_out)))
            resolution //= 1 if is_last else 2
        self.down = nn.ModuleList(levels)
        bottom = shape.channels * shape.channel_multipliers[-1]
        self.mid = Middle(bottom, shape.dropout)
        self.norm_out = normalize(bottom)
        out = 2 * shape.z_channels if shape.double_z else shape.z_channels
        self.conv_out = nn.Conv2d(bottom, out, kernel_size=3, padding=1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Encode an image in [-1, 1] into latents."""
        h: torch.Tensor = self.conv_in(x)
        for level in self.down:
            h = level(h)
        latents: torch.Tensor = self.conv_out(swish(self.norm_out(self.mid(h))))
        return latents


class Decoder(nn.Module):
    """Paints a grid of latent vectors back into an image."""

    def __init__(self, shape: AutoencoderShape) -> None:
        super().__init__()
        channels_in = shape.channels * shape.channel_multipliers[-1]
        resolution = shape.resolution // shape.downsampling_factor
        self.conv_in = nn.Conv2d(shape.z_channels, channels_in, kernel_size=3, padding=1)
        self.mid = Middle(channels_in, shape.dropout)
        # Built from the lowest resolution up, stored in the original's order (highest first).
        levels: list[DecoderLevel] = []
        for level in reversed(range(shape.levels)):
            channels_out = shape.channels * shape.channel_multipliers[level]
            blocks = nn.ModuleList()
            attn = nn.ModuleList()
            for _ in range(shape.res_blocks + 1):
                blocks.append(ResnetBlock(channels_in, channels_out, shape.dropout))
                channels_in = channels_out
                if resolution in shape.attention_resolutions:
                    attn.append(AttnBlock(channels_out))
            is_first = level == 0
            levels.insert(
                0, DecoderLevel(blocks, attn, None if is_first else Upsample(channels_out))
            )
            resolution *= 1 if is_first else 2
        self.up = nn.ModuleList(levels)
        self.norm_out = normalize(channels_in)
        self.conv_out = nn.Conv2d(channels_in, shape.out_channels, kernel_size=3, padding=1)

    def forward(self, z: torch.Tensor) -> torch.Tensor:
        """Decode latents into an image in roughly [-1, 1]."""
        h: torch.Tensor = self.mid(self.conv_in(z))
        for level in reversed(self.up):
            h = level(h)
        image: torch.Tensor = self.conv_out(swish(self.norm_out(h)))
        return image

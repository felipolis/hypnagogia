"""The cutouts: the random, distorted crops CLIP judges the image by at every step.

From Katherine Crowson's VQGAN+CLIP notebook (MIT, see `LICENSES/vqgan-clip.txt`), with the
augmentations of the 2021 "VQGAN+CLIP (Updated)" notebook. CLIP never sees the whole image,
only dozens of crops of every size; satisfying all of them at once is what repeats motifs
across the canvas and gives these images their dreamlike feel.
"""

import math

import kornia.augmentation as K  # noqa: N812
import torch
from torch import nn
from torch.nn import functional as F  # noqa: N812

LANCZOS_LOBES = 2
# How strongly each augmentation is applied, and how often (probability).
FLIP_PROBABILITY = 0.5
SHARPNESS = 0.3
SHARPNESS_PROBABILITY = 0.4
AFFINE_DEGREES = 30
AFFINE_TRANSLATE = 0.1
AFFINE_PROBABILITY = 0.8
PERSPECTIVE_DISTORTION = 0.2
PERSPECTIVE_PROBABILITY = 0.4
JITTER_HUE = 0.01
JITTER_SATURATION = 0.01
JITTER_PROBABILITY = 0.7
# The most noise a cutout gets, as a fraction of its brightness range.
NOISE_FACTOR = 0.1


def _sinc(x: torch.Tensor) -> torch.Tensor:
    return torch.where(x != 0, torch.sin(math.pi * x) / (math.pi * x), x.new_ones([]))


def _lanczos(x: torch.Tensor, lobes: int) -> torch.Tensor:
    inside = torch.logical_and(-lobes < x, x < lobes)
    kernel = torch.where(inside, _sinc(x) * _sinc(x / lobes), x.new_zeros([]))
    return kernel / kernel.sum()


def _ramp(ratio: float, width: int) -> torch.Tensor:
    count = math.ceil(width / ratio + 1)
    steps = torch.arange(count, dtype=torch.float32) * ratio
    return torch.cat([-steps[1:].flip([0]), steps])[1:-1]


def resample(images: torch.Tensor, size: tuple[int, int]) -> torch.Tensor:
    """Resize `(batch, channels, height, width)` images, filtering first when shrinking."""
    batch, channels, height, width = images.shape
    target_height, target_width = size
    flat = images.view([batch * channels, 1, height, width])
    if target_height < height:
        kernel = _lanczos(_ramp(target_height / height, LANCZOS_LOBES), LANCZOS_LOBES)
        kernel = kernel.to(flat.device, flat.dtype)
        pad = (kernel.shape[0] - 1) // 2
        flat = F.conv2d(F.pad(flat, (0, 0, pad, pad), "reflect"), kernel[None, None, :, None])
    if target_width < width:
        kernel = _lanczos(_ramp(target_width / width, LANCZOS_LOBES), LANCZOS_LOBES)
        kernel = kernel.to(flat.device, flat.dtype)
        pad = (kernel.shape[0] - 1) // 2
        flat = F.conv2d(F.pad(flat, (pad, pad, 0, 0), "reflect"), kernel[None, None, None, :])
    filtered = flat.view([batch, channels, height, width])
    return F.interpolate(filtered, size, mode="bicubic", align_corners=True)


class Cutouts(nn.Module):
    """Cuts an image into many augmented square crops, sized for CLIP."""

    def __init__(self, cut_size: int, count: int, power: float) -> None:
        """Make `count` crops of `cut_size` pixels.

        `power` skews the crop sizes: above 1 most crops are small, details; below 1
        most are large, the whole composition.
        """
        super().__init__()
        self.cut_size = cut_size
        self.count = count
        self.power = power
        self.augmentations = nn.Sequential(
            K.RandomHorizontalFlip(p=FLIP_PROBABILITY),
            K.RandomSharpness(SHARPNESS, p=SHARPNESS_PROBABILITY),
            K.RandomAffine(
                degrees=AFFINE_DEGREES,
                translate=AFFINE_TRANSLATE,
                p=AFFINE_PROBABILITY,
                padding_mode="border",
            ),
            K.RandomPerspective(PERSPECTIVE_DISTORTION, p=PERSPECTIVE_PROBABILITY),
            K.ColorJitter(hue=JITTER_HUE, saturation=JITTER_SATURATION, p=JITTER_PROBABILITY),
        )

    def forward(self, image: torch.Tensor) -> torch.Tensor:
        """`count` crops of a `(1, channels, height, width)` image, as one batch."""
        height, width = image.shape[2:4]
        max_size = min(width, height)
        min_size = min(width, height, self.cut_size)
        crops = []
        for _ in range(self.count):
            size = int(torch.rand([]) ** self.power * (max_size - min_size) + min_size)
            left = int(torch.randint(0, width - size + 1, ()))
            top = int(torch.randint(0, height - size + 1, ()))
            crop = image[:, :, top : top + size, left : left + size]
            crops.append(resample(crop, (self.cut_size, self.cut_size)))
        batch: torch.Tensor = self.augmentations(torch.cat(crops, dim=0))
        noise = batch.new_empty([self.count, 1, 1, 1]).uniform_(0, NOISE_FACTOR)
        return batch + noise * torch.randn_like(batch)

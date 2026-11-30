"""A VQGAN: an encoder, a codebook and a decoder, as dreaming uses them."""

import torch
from torch import nn

from hypnagogia_engine.vqgan.autoencoder import AutoencoderShape, Decoder, Encoder
from hypnagogia_engine.vqgan.codebook import Codebook


class Vqgan(nn.Module):
    """Paints images out of codebook vectors, and finds the vectors of an image."""

    def __init__(self, shape: AutoencoderShape, codebook: Codebook) -> None:
        super().__init__()
        self.shape = shape
        self.encoder = Encoder(shape)
        self.decoder = Decoder(shape)
        self.quantize = codebook
        self.quant_conv = nn.Conv2d(shape.z_channels, codebook.dimensions, kernel_size=1)
        self.post_quant_conv = nn.Conv2d(codebook.dimensions, shape.z_channels, kernel_size=1)

    @property
    def codebook(self) -> Codebook:
        """The vocabulary of latent vectors."""
        return self.quantize

    def decode(self, codes: torch.Tensor) -> torch.Tensor:
        """Paint `(batch, dimensions, height, width)` code vectors into an image in [-1, 1]."""
        image: torch.Tensor = self.decoder(self.post_quant_conv(codes))
        return image

    def encode(self, image: torch.Tensor) -> torch.Tensor:
        """The code vectors of an image in [-1, 1], as `(batch, dimensions, height, width)`."""
        indices = self.codebook.nearest(self.quant_conv(self.encoder(image)))
        return self.codebook.codes[indices].movedim(-1, 1)

"""Builds a VQGAN from the config and checkpoint its authors published.

Three kinds of checkpoint exist. Most are a plain VQGAN (taming's `VQModel`); one uses a
Gumbel codebook (`GumbelVQ`); the rest are whole image transformers (`Net2NetTransformer`)
whose first stage is the VQGAN, stored under the `first_stage_model.` prefix.
"""

import zipfile
from pathlib import Path
from typing import Literal

import torch
import yaml
from pydantic import BaseModel, ConfigDict

from hypnagogia_engine.vqgan.autoencoder import AutoencoderShape
from hypnagogia_engine.vqgan.codebook import Codebook, GumbelCodebook, NearestCodebook
from hypnagogia_engine.vqgan.model import Vqgan

GUMBEL = "taming.models.vqgan.GumbelVQ"
TRANSFORMER_PREFIX = "first_stage_model."

# Checkpoints are loaded with `weights_only`, which runs no code from the file. Some also
# record PyTorch Lightning's checkpoint callback, an object it refuses; this empty class,
# under the same name, lets that record load as a harmless blank, then it is discarded.
_TRAINING_CALLBACK = type(
    "ModelCheckpoint",
    (),
    {"__module__": "pytorch_lightning.callbacks.model_checkpoint", "__slots__": ()},
)


class _Config(BaseModel):
    # The configs carry training settings (losses, schedules) dreaming does not need.
    model_config = ConfigDict(extra="ignore", frozen=True)


class DdConfig(_Config):
    """The autoencoder's architecture, under the original's names."""

    ch: int
    ch_mult: tuple[int, ...]
    num_res_blocks: int
    attn_resolutions: tuple[int, ...]
    resolution: int
    in_channels: int
    out_ch: int
    z_channels: int
    double_z: bool
    dropout: float = 0.0

    def shape(self) -> AutoencoderShape:
        """The architecture under this project's names."""
        return AutoencoderShape(
            channels=self.ch,
            channel_multipliers=self.ch_mult,
            res_blocks=self.num_res_blocks,
            attention_resolutions=self.attn_resolutions,
            resolution=self.resolution,
            in_channels=self.in_channels,
            out_channels=self.out_ch,
            z_channels=self.z_channels,
            double_z=self.double_z,
            dropout=self.dropout,
        )


class VqganParams(_Config):
    """What a `VQModel` or `GumbelVQ` is built from."""

    ddconfig: DdConfig
    n_embed: int
    embed_dim: int


class VqganTarget(_Config):
    """A VQGAN, plain or Gumbel."""

    target: Literal["taming.models.vqgan.VQModel", "taming.models.vqgan.GumbelVQ"]
    params: VqganParams


class TransformerParams(_Config):
    """What a `Net2NetTransformer` is built from; only its first stage matters here."""

    first_stage_config: VqganTarget


class TransformerTarget(_Config):
    """An image transformer that holds a VQGAN as its first stage."""

    target: Literal["taming.models.cond_transformer.Net2NetTransformer"]
    params: TransformerParams


class ConfigFile(_Config):
    """The top of a published `config.yaml`."""

    model: VqganTarget | TransformerTarget


class UnsupportedCheckpointError(ValueError):
    """A checkpoint this project cannot load."""


def load_vqgan(config_path: Path, checkpoint_path: Path) -> Vqgan:
    """Build the VQGAN a config describes and fill it with the checkpoint's weights.

    The model comes back on the CPU, in evaluation mode, with its weights frozen.
    """
    with config_path.open(encoding="utf-8") as file:
        config = ConfigFile.model_validate(yaml.safe_load(file))
    match config.model:
        case TransformerTarget(params=params):
            vqgan_config, prefix = params.first_stage_config, TRANSFORMER_PREFIX
        case VqganTarget() as plain_or_gumbel:
            vqgan_config, prefix = plain_or_gumbel, ""
    model = _build(vqgan_config)
    model.load_state_dict(_own_weights(checkpoint_path, prefix, model), strict=True)
    return model.eval().requires_grad_(requires_grad=False)


def _build(config: VqganTarget) -> Vqgan:
    params = config.params
    shape = params.ddconfig.shape()
    codebook: Codebook
    if config.target == GUMBEL:
        codebook = GumbelCodebook(shape.z_channels, params.n_embed, params.embed_dim)
    else:
        codebook = NearestCodebook(params.n_embed, params.embed_dim)
    return Vqgan(shape, codebook)


def _own_weights(checkpoint_path: Path, prefix: str, model: Vqgan) -> dict[str, torch.Tensor]:
    """The checkpoint's weights for `model`'s own parameters, without the prefix.

    Checkpoints also hold what training needed (the loss and its discriminator, and for
    transformers the transformer itself); those are left out.
    """
    # Checkpoints saved in the zip format are memory-mapped, so a transformer of several
    # gigabytes is never read whole; older ones use a format that cannot be mapped.
    with torch.serialization.safe_globals([_TRAINING_CALLBACK]):
        checkpoint = torch.load(
            checkpoint_path,
            map_location="cpu",
            weights_only=True,
            mmap=zipfile.is_zipfile(checkpoint_path),
        )
    state = checkpoint["state_dict"]
    wanted = model.state_dict().keys()
    weights = {
        name.removeprefix(prefix): tensor
        for name, tensor in state.items()
        if name.startswith(prefix) and name.removeprefix(prefix) in wanted
    }
    missing = wanted - weights.keys()
    if missing:
        message = f"{checkpoint_path.name} lacks {len(missing)} weights, e.g. {min(missing)}."
        raise UnsupportedCheckpointError(message)
    return weights

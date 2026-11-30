from pathlib import Path

import pytest
import torch
import yaml

from hypnagogia_engine.vqgan import UnsupportedCheckpointError, load_vqgan
from hypnagogia_engine.vqgan.autoencoder import AutoencoderShape
from hypnagogia_engine.vqgan.codebook import GumbelCodebook, NearestCodebook
from hypnagogia_engine.vqgan.model import Vqgan

# A miniature of the published ImageNet models: same layout, far fewer channels.
DDCONFIG = {
    "double_z": False,
    "z_channels": 8,
    "resolution": 32,
    "in_channels": 3,
    "out_ch": 3,
    "ch": 32,
    "ch_mult": [1, 2],
    "num_res_blocks": 1,
    "attn_resolutions": [16],
    "dropout": 0.0,
}
SHAPE = AutoencoderShape(
    channels=32,
    channel_multipliers=(1, 2),
    res_blocks=1,
    attention_resolutions=(16,),
    resolution=32,
    in_channels=3,
    out_channels=3,
    z_channels=8,
    double_z=False,
    dropout=0.0,
)
CODES = 16
SIDE = 32


def _model() -> Vqgan:
    return Vqgan(SHAPE, NearestCodebook(CODES, SHAPE.z_channels)).eval()


def test_keeps_the_original_weight_names() -> None:
    names = _model().state_dict().keys()
    for expected in (
        "encoder.down.0.block.0.norm1.weight",
        "encoder.down.0.downsample.conv.weight",
        "encoder.mid.attn_1.q.weight",
        "decoder.up.1.upsample.conv.weight",
        "decoder.up.0.block.0.nin_shortcut.weight",
        "quantize.embedding.weight",
        "post_quant_conv.weight",
    ):
        assert expected in names


def test_gumbel_codebooks_keep_their_names() -> None:
    model = Vqgan(SHAPE, GumbelCodebook(SHAPE.z_channels, CODES, SHAPE.z_channels))
    assert {"quantize.proj.weight", "quantize.embed.weight"} <= model.state_dict().keys()


def test_paints_and_reads_back_images_of_the_right_shape() -> None:
    model = _model()
    image = torch.rand(1, 3, SIDE, SIDE) * 2 - 1
    with torch.no_grad():
        codes = model.encode(image)
        painted = model.decode(codes)
    grid = SIDE // SHAPE.downsampling_factor
    assert codes.shape == (1, SHAPE.z_channels, grid, grid)
    assert painted.shape == image.shape


def _write_checkpoint(folder: Path, target: str, state: dict[str, torch.Tensor]) -> Path:
    torch.save({"state_dict": state}, folder / "model.ckpt")
    vqgan = {
        "target": "taming.models.vqgan.VQModel",
        "params": {"ddconfig": DDCONFIG, "n_embed": CODES, "embed_dim": SHAPE.z_channels},
    }
    model = (
        vqgan
        if target == "vqgan"
        else {
            "target": "taming.models.cond_transformer.Net2NetTransformer",
            "params": {"first_stage_config": vqgan},
        }
    )
    (folder / "config.yaml").write_text(yaml.safe_dump({"model": model}), encoding="utf-8")
    return folder


def test_loads_a_plain_checkpoint_and_skips_the_training_weights(tmp_path: Path) -> None:
    source = _model().state_dict()
    state = {**source, "loss.discriminator.weight": torch.zeros(1)}
    folder = _write_checkpoint(tmp_path, "vqgan", state)
    loaded = load_vqgan(folder / "config.yaml", folder / "model.ckpt")
    assert torch.equal(
        loaded.state_dict()["quantize.embedding.weight"], source["quantize.embedding.weight"]
    )
    assert not loaded.training


def test_loads_the_first_stage_of_a_transformer_checkpoint(tmp_path: Path) -> None:
    source = _model().state_dict()
    state = {f"first_stage_model.{name}": value for name, value in source.items()}
    state["transformer.tok_emb.weight"] = torch.zeros(1)
    folder = _write_checkpoint(tmp_path, "transformer", state)
    loaded = load_vqgan(folder / "config.yaml", folder / "model.ckpt")
    assert torch.equal(
        loaded.state_dict()["post_quant_conv.weight"], source["post_quant_conv.weight"]
    )


def test_refuses_checkpoints_that_miss_weights(tmp_path: Path) -> None:
    state = dict(_model().state_dict())
    del state["post_quant_conv.weight"]
    folder = _write_checkpoint(tmp_path, "vqgan", state)
    with pytest.raises(UnsupportedCheckpointError, match="lacks 1 weights"):
        load_vqgan(folder / "config.yaml", folder / "model.ckpt")

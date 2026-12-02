import re
from pathlib import PurePosixPath

import open_clip
import pytest
from open_clip.pretrained import get_pretrained_cfg

from hypnagogia_engine.catalog import UnknownModelError, load_catalog

# OpenCLIP's tag for OpenAI's original weights.
OPENAI_TAG = "openai"
HUGGING_FACE = "huggingface.co"
# A git commit, so the file at that address can never change.
REVISION = re.compile(r"[0-9a-f]{40}")
SHA256 = re.compile(r"[0-9a-f]{64}")


def test_every_id_is_unique() -> None:
    catalog = load_catalog()
    for entries in (catalog.vqgans, catalog.perceptors):
        ids = [entry.id for entry in entries]
        assert len(ids) == len(set(ids))


def test_the_defaults_are_in_the_catalog() -> None:
    catalog = load_catalog()
    assert catalog.vqgan(catalog.defaults.vqgan).id == catalog.defaults.vqgan
    assert catalog.perceptor(catalog.defaults.perceptor).id == catalog.defaults.perceptor


def test_unknown_models_name_the_known_ones() -> None:
    with pytest.raises(UnknownModelError, match="imagenet-16384"):
        load_catalog().vqgan("wikiart-16384")


def test_input_sizes_match_the_clip_models() -> None:
    for perceptor in load_catalog().perceptors:
        config = open_clip.get_model_config(perceptor.architecture)
        assert config is not None, perceptor.architecture
        assert config["vision_cfg"]["image_size"] == perceptor.input_size, perceptor.id


def test_clip_weights_are_openais_pinned_at_a_revision() -> None:
    for perceptor in load_catalog().perceptors:
        weights = perceptor.weights
        organization, name, resolve, revision, file_name = PurePosixPath(
            weights.url.path or ""
        ).parts[1:]
        # The repository OpenCLIP itself downloads OpenAI's weights from.
        hub = get_pretrained_cfg(perceptor.architecture, OPENAI_TAG)["hf_hub"]
        assert weights.url.host == HUGGING_FACE, perceptor.id
        assert f"{organization}/{name}/" == hub, perceptor.id
        assert resolve == "resolve", perceptor.id
        assert REVISION.fullmatch(revision), perceptor.id
        assert file_name.endswith(".safetensors"), perceptor.id
        assert SHA256.fullmatch(weights.sha256), perceptor.id
        assert weights.bytes > 0, perceptor.id

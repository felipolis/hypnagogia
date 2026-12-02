import hashlib
from pathlib import Path

import pytest

from hypnagogia_engine import store as store_module
from hypnagogia_engine.catalog import PerceptorEntry
from hypnagogia_engine.store import ModelStore
from hypnagogia_engine.weights import RemoteFile

WEIGHTS = b"critic" * 1000
REVISION = "0123456789abcdef0123456789abcdef01234567"
REPOSITORY = "resnet50_clip.openai"
LEGACY = f"models--timm--{REPOSITORY}"


def _entry(content: bytes = WEIGHTS) -> PerceptorEntry:
    return PerceptorEntry.model_validate(
        {
            "id": "rn50",
            "name": "RN50",
            "architecture": "RN50",
            "inputSize": 224,
            "weights": {
                "url": f"https://huggingface.co/timm/{REPOSITORY}/resolve/{REVISION}/open_clip_model.safetensors",
                "sha256": hashlib.sha256(content).hexdigest(),
                "bytes": len(content),
            },
        }
    )


def _old_cache(root: Path, content: bytes) -> Path:
    """A CLIP as OpenCLIP cached it before the weights were pinned."""
    snapshot = root / "clip" / LEGACY / "snapshots" / "old-revision"
    snapshot.mkdir(parents=True)
    (snapshot / "open_clip_model.safetensors").write_bytes(content)
    (root / "clip" / ".locks" / LEGACY).mkdir(parents=True)
    return snapshot


def _downloading(downloads: list[RemoteFile]) -> object:
    def ensure_file(remote: RemoteFile, destination: Path, _progress: object = None) -> Path:
        downloads.append(remote)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(WEIGHTS)
        return destination

    return ensure_file


def test_keeps_a_clip_downloaded_before_the_pinning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _old_cache(tmp_path, WEIGHTS)
    downloads: list[RemoteFile] = []
    monkeypatch.setattr(store_module, "ensure_file", _downloading(downloads))
    weights = ModelStore(tmp_path).ensure_perceptor(_entry())
    assert weights.read_bytes() == WEIGHTS
    assert downloads == [_entry().weights], "the moved file is handed on to be checked"
    assert not (tmp_path / "clip" / LEGACY).exists()
    assert not (tmp_path / "clip" / ".locks" / LEGACY).exists()


def test_downloads_a_clip_whose_old_copy_is_not_the_pinned_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _old_cache(tmp_path, b"another revision")
    downloads: list[RemoteFile] = []
    monkeypatch.setattr(store_module, "ensure_file", _downloading(downloads))
    store = ModelStore(tmp_path)
    store.ensure_perceptor(_entry())
    assert downloads == [_entry().weights]
    assert not (tmp_path / "clip" / LEGACY).exists()
    assert store.perceptor_weights(_entry()).read_bytes() == WEIGHTS

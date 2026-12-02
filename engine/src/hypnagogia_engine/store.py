"""Where downloaded models live on disk."""

import logging
import shutil
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from hypnagogia_engine.catalog import PerceptorEntry, VqganEntry
from hypnagogia_engine.weights import Progress, RemoteFile, ensure_file, is_pinned

VQGAN_FOLDER = "vqgan"
CLIP_FOLDER = "clip"
CONFIG_NAME = "config.yaml"
CHECKPOINT_NAME = "model.ckpt"
WEIGHTS_NAME = "weights.safetensors"

# Before the CLIPs were pinned, OpenCLIP downloaded them into CLIP_FOLDER as a Hugging Face
# cache: a `models--<organization>--<name>` folder per repository, with the weights in a
# snapshot per revision, and a lock folder of the same name.
LEGACY_REPOSITORY_PREFIX = "models--"
LEGACY_REPOSITORY_SEPARATOR = "--"
LEGACY_LOCKS_FOLDER = ".locks"
LEGACY_WEIGHTS_NAME = "open_clip_model.safetensors"
LEGACY_SNAPSHOTS = f"snapshots/*/{LEGACY_WEIGHTS_NAME}"

_logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class VqganFiles:
    """The two files a VQGAN is loaded from."""

    config: Path
    checkpoint: Path


@dataclass(frozen=True)
class ModelStore:
    """A folder of downloaded models, one subfolder per kind."""

    root: Path

    def vqgan_files(self, entry: VqganEntry) -> VqganFiles:
        """Where a VQGAN's files are, or will be once downloaded."""
        folder = self.root / VQGAN_FOLDER / entry.id
        return VqganFiles(config=folder / CONFIG_NAME, checkpoint=folder / CHECKPOINT_NAME)

    def has_vqgan(self, entry: VqganEntry) -> bool:
        """Whether a VQGAN is downloaded."""
        files = self.vqgan_files(entry)
        return files.config.exists() and files.checkpoint.exists()

    def ensure_vqgan(self, entry: VqganEntry, progress: Progress | None = None) -> VqganFiles:
        """A VQGAN's files, downloading whichever are missing."""
        files = self.vqgan_files(entry)
        ensure_file(entry.config, files.config)
        ensure_file(entry.checkpoint, files.checkpoint, progress)
        return files

    def perceptor_weights(self, entry: PerceptorEntry) -> Path:
        """Where a CLIP's weights are, or will be once downloaded."""
        return self.root / CLIP_FOLDER / entry.id / WEIGHTS_NAME

    def ensure_perceptor(self, entry: PerceptorEntry, progress: Progress | None = None) -> Path:
        """A CLIP's weights, downloaded first unless they are already here."""
        weights = self.perceptor_weights(entry)
        if not weights.exists():
            self._adopt_legacy(entry, weights)
        return ensure_file(entry.weights, weights, progress)

    def _adopt_legacy(self, entry: PerceptorEntry, weights: Path) -> None:
        """Keeps a CLIP that OpenCLIP downloaded before the pinning, if it is the pinned file.

        It is moved into place rather than downloaded again; the rest of its old cache, a
        revision that is not pinned included, is removed.
        """
        clip = self.root / CLIP_FOLDER
        name = _legacy_folder(entry.weights)
        repository = clip / name
        if not repository.is_dir():
            return
        for snapshot in repository.glob(LEGACY_SNAPSHOTS):
            # Where symbolic links work, a snapshot links to the file itself, a blob.
            downloaded = snapshot.resolve()
            if is_pinned(downloaded, entry.weights):
                weights.parent.mkdir(parents=True, exist_ok=True)
                downloaded.replace(weights)
                break
        for folder in (repository, clip / LEGACY_LOCKS_FOLDER / name):
            try:
                shutil.rmtree(folder)
            except FileNotFoundError:
                continue
            except OSError:
                # Only space is lost: the dream goes on with the pinned weights.
                _logger.warning("Could not remove the old CLIP cache %s", folder, exc_info=True)


def _legacy_folder(weights: RemoteFile) -> str:
    """OpenCLIP's cache folder for the repository the weights come from.

    `https://huggingface.co/timm/resnet50_clip.openai/resolve/...` was cached in
    `models--timm--resnet50_clip.openai`.
    """
    organization, name = PurePosixPath(weights.url.path or "").parts[1:3]
    return f"{LEGACY_REPOSITORY_PREFIX}{organization}{LEGACY_REPOSITORY_SEPARATOR}{name}"

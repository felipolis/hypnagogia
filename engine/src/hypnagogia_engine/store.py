"""Where downloaded models live on disk."""

from dataclasses import dataclass
from pathlib import Path

from hypnagogia_engine.catalog import VqganEntry
from hypnagogia_engine.weights import Progress, ensure_file

VQGAN_FOLDER = "vqgan"
CLIP_FOLDER = "clip"
CONFIG_NAME = "config.yaml"
CHECKPOINT_NAME = "model.ckpt"


@dataclass(frozen=True)
class VqganFiles:
    """The two files a VQGAN is loaded from."""

    config: Path
    checkpoint: Path


@dataclass(frozen=True)
class ModelStore:
    """A folder of downloaded models, one subfolder per kind."""

    root: Path

    @property
    def clip_cache(self) -> Path:
        """Where OpenCLIP keeps the CLIP weights it downloads."""
        return self.root / CLIP_FOLDER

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

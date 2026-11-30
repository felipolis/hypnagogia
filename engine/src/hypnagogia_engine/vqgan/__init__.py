"""VQGAN, the image model that paints the dreams, ported from taming-transformers."""

from hypnagogia_engine.vqgan.checkpoint import UnsupportedCheckpointError, load_vqgan
from hypnagogia_engine.vqgan.model import Vqgan

__all__ = ["UnsupportedCheckpointError", "Vqgan", "load_vqgan"]

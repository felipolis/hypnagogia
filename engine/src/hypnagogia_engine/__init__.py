"""Hypnagogia's dream engine: VQGAN+CLIP, the way it was done in 2021.

The same API serves the command line, the Colab notebook and the desktop Atelier:

    catalog = load_catalog()
    dreamer = Dreamer(catalog, ModelStore(models_folder), best_device())
    settings = DreamSettings(
        prompts=parse_prompts("a lighthouse"),
        vqgan=catalog.defaults.vqgan,
        perceptors=(catalog.defaults.perceptor,),
    )
    dream = dreamer.dream(settings)
    with Recorder(folder, dream.width, dream.height, settings.iterations) as recorder:
        for step in dream.steps:
            recorder.add(step)
        recorder.finish(settings.model_copy(update={"seed": dream.seed}), dream.width, dream.height)
"""

from hypnagogia_engine.catalog import Catalog, load_catalog
from hypnagogia_engine.dreaming.dreamer import Dream, Dreamer, DreamStep, best_device
from hypnagogia_engine.dreaming.prompts import PromptError, WeightedPrompt, parse_prompts
from hypnagogia_engine.dreaming.quality import QUALITIES, Quality, QualityPreset
from hypnagogia_engine.dreaming.settings import DreamSettings
from hypnagogia_engine.recording import Recorder, Recording
from hypnagogia_engine.store import ModelStore

__all__ = [
    "QUALITIES",
    "Catalog",
    "Dream",
    "DreamSettings",
    "DreamStep",
    "Dreamer",
    "ModelStore",
    "PromptError",
    "Quality",
    "QualityPreset",
    "Recorder",
    "Recording",
    "WeightedPrompt",
    "best_device",
    "load_catalog",
    "parse_prompts",
]

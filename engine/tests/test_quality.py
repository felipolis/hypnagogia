from itertools import pairwise

from hypnagogia_engine.catalog import load_catalog
from hypnagogia_engine.dreaming.quality import QUALITIES, Quality


def test_every_quality_has_a_preset() -> None:
    assert set(QUALITIES) == set(Quality)


def test_every_preset_judges_with_catalog_models() -> None:
    catalog = load_catalog()
    for preset in QUALITIES.values():
        for model_id in preset.perceptors:
            assert catalog.perceptor(model_id).id == model_id


def test_higher_qualities_add_critics_and_steps() -> None:
    presets = [QUALITIES[quality] for quality in Quality]
    for lower, higher in pairwise(presets):
        assert set(lower.perceptors) < set(higher.perceptors)
        assert lower.iterations < higher.iterations
        assert lower.memory_bytes < higher.memory_bytes

import pytest

from hypnagogia_engine.catalog import UnknownModelError, load_catalog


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

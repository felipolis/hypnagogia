import json
import re
from pathlib import Path

import pytest

from hypnagogia_engine.catalog import load_catalog
from hypnagogia_engine.dreaming.quality import Quality

ENGINE = Path(__file__).parents[1]
NOTEBOOKS = sorted((ENGINE / "notebooks").glob("*.ipynb"))
ROOMS = ENGINE.parent / "collection" / "rooms.json"


def _code(notebook: Path) -> str:
    cells = json.loads(notebook.read_text(encoding="utf-8"))["cells"]
    return "".join("".join(cell["source"]) for cell in cells if cell["cell_type"] == "code")


def _choices(notebook: Path, field: str) -> set[str]:
    """The options of a Colab dropdown: `field = "x"  # @param ["x", "y"]`."""
    match = re.search(rf"^{field} = .*# @param (\[.*\])$", _code(notebook), re.MULTILINE)
    assert match is not None, f"{notebook.name} has no {field} dropdown"
    return set(json.loads(match.group(1)))


def _checkbox(notebook: Path, field: str) -> bool:
    """Whether the notebook has a Colab checkbox: `field = False  # @param {type:"boolean"}`."""
    pattern = rf'^{field} = (True|False)  # @param {{type:"boolean"}}$'
    return re.search(pattern, _code(notebook), re.MULTILINE) is not None


@pytest.mark.parametrize("notebook", NOTEBOOKS, ids=lambda path: path.name)
def test_notebooks_are_saved_without_outputs(notebook: Path) -> None:
    for cell in json.loads(notebook.read_text(encoding="utf-8"))["cells"]:
        if cell["cell_type"] == "code":
            assert cell["outputs"] == []
            assert cell["execution_count"] is None


def test_the_atelier_offers_exactly_the_catalog_models_and_qualities() -> None:
    atelier = ENGINE / "notebooks" / "atelier.ipynb"
    catalog = load_catalog()
    assert _choices(atelier, "vqgan") == {entry.id for entry in catalog.vqgans}
    assert _choices(atelier, "quality") == {*Quality, "custom"}
    # One checkbox per critic, named after its id, and the code reads each back by its id.
    for entry in catalog.perceptors:
        field = entry.id.replace("-", "_")
        assert _checkbox(atelier, field), entry.id
        assert f'"{entry.id}": {field},' in _code(atelier), entry.id


def test_the_collection_notebook_offers_every_room() -> None:
    rooms = {room["id"] for room in json.loads(ROOMS.read_text(encoding="utf-8"))}
    assert _choices(ENGINE / "notebooks" / "collection.ipynb", "room") == {"all", *rooms}

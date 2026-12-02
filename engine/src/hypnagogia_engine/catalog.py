"""The models a dream can be made with, read from `catalog.json`.

The catalog is the single list of models in the project: the engine downloads and loads
what it describes, and the website and the desktop app present the same entries. Facts only
the website shows (what a VQGAN was trained on, when a CLIP came out) are left to it.
"""

from functools import cache
from importlib.resources import files

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from hypnagogia_engine.weights import RemoteFile

CATALOG_FILE = "catalog.json"


class _Entry(BaseModel):
    model_config = ConfigDict(frozen=True, alias_generator=to_camel)


class VqganEntry(_Entry):
    """A VQGAN: the painter, whose training data shapes every texture it can draw."""

    id: str
    name: str
    config: RemoteFile
    checkpoint: RemoteFile


class PerceptorEntry(_Entry):
    """A CLIP model: the critic that tells the painter how close it is to the prompt."""

    id: str
    name: str
    # The model's name in OpenCLIP, which loads OpenAI's original weights.
    architecture: str
    # The side of the square images it judges, in pixels, which is the smallest cutout. A
    # dream takes it from the loaded model; it is listed here for the website, which shows
    # cutouts without loading CLIP, and a test keeps the two equal.
    input_size: int
    # OpenAI's weights in OpenCLIP's format, at a fixed revision of the repository that hosts
    # them, so every dream judges with exactly the same critic.
    weights: RemoteFile


class Defaults(_Entry):
    """The models a dream uses unless told otherwise."""

    vqgan: str
    perceptor: str


class UnknownModelError(LookupError):
    """No model in the catalog has the requested id."""


class Catalog(_Entry):
    """Every model the engine knows."""

    vqgans: tuple[VqganEntry, ...]
    perceptors: tuple[PerceptorEntry, ...]
    defaults: Defaults

    def vqgan(self, model_id: str) -> VqganEntry:
        """The VQGAN with this id."""
        for entry in self.vqgans:
            if entry.id == model_id:
                return entry
        raise UnknownModelError(_unknown("VQGAN", model_id, self.vqgans))

    def perceptor(self, model_id: str) -> PerceptorEntry:
        """The CLIP model with this id."""
        for entry in self.perceptors:
            if entry.id == model_id:
                return entry
        raise UnknownModelError(_unknown("CLIP model", model_id, self.perceptors))


def _unknown(kind: str, model_id: str, entries: tuple[VqganEntry | PerceptorEntry, ...]) -> str:
    known = ", ".join(entry.id for entry in entries)
    return f"There is no {kind} called {model_id!r}. Known: {known}."


@cache
def load_catalog() -> Catalog:
    """The catalog shipped with the engine."""
    source = files(__package__).joinpath(CATALOG_FILE).read_text(encoding="utf-8")
    return Catalog.model_validate_json(source)

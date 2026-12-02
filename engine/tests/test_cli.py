import sys
from pathlib import Path

import pytest

from hypnagogia_engine.cli import main

# argparse's exit status for a mistake in the command.
USAGE_ERROR = 2


def _refused(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], *command: str
) -> str:
    monkeypatch.setattr(sys, "argv", ["hypnagogia", *command])
    with pytest.raises(SystemExit) as exit_info:
        main()
    assert exit_info.value.code == USAGE_ERROR
    return capsys.readouterr().err


@pytest.mark.parametrize(
    ("command", "explanation"),
    [
        (["a photo: sunset"], "a photo: sunset"),
        (["", "--init-image", "start.png"], "at least one prompt"),
        (["a lighthouse", "--size", "32x32"], "width"),
        (["a lighthouse", "--vqgan", "wikiart-16384"], "invalid choice"),
        (["a lighthouse", "--perceptor", "vit-b-32", "vit-h-14"], "invalid choice"),
    ],
)
def test_refuses_a_dream_it_cannot_make_before_loading_anything(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    command: list[str],
    explanation: str,
) -> None:
    models, out = tmp_path / "models", tmp_path / "dream"
    error = _refused(
        monkeypatch, capsys, "--models", str(models), "dream", *command, "--out", str(out)
    )
    assert explanation in error
    assert not models.exists()
    assert not out.exists()

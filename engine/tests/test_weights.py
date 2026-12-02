import hashlib
from pathlib import Path

import httpx
import pytest

from hypnagogia_engine.weights import ChecksumError, DownloadError, RemoteFile, ensure_file

CONTENT = b"codebook" * 1000
URL = "https://models.test/model.ckpt"


def _remote(content: bytes = CONTENT) -> RemoteFile:
    digest = hashlib.sha256(content).hexdigest()
    return RemoteFile.model_validate({"url": URL, "sha256": digest, "bytes": len(content)})


def _serving(content: bytes, *, honour_ranges: bool = True) -> httpx.Client:
    def respond(request: httpx.Request) -> httpx.Response:
        start = request.headers.get("Range", "bytes=0-").removeprefix("bytes=").rstrip("-")
        if honour_ranges and int(start):
            return httpx.Response(httpx.codes.PARTIAL_CONTENT, content=content[int(start) :])
        return httpx.Response(httpx.codes.OK, content=content)

    return httpx.Client(transport=httpx.MockTransport(respond))


def test_downloads_and_verifies_a_file(tmp_path: Path) -> None:
    destination = tmp_path / "model.ckpt"
    seen: list[int] = []
    ensure_file(
        _remote(), destination, lambda done, _total: seen.append(done), client=_serving(CONTENT)
    )
    assert destination.read_bytes() == CONTENT
    assert seen[-1] == len(CONTENT)


@pytest.mark.parametrize("honour_ranges", [True, False])
def test_resumes_an_interrupted_download(tmp_path: Path, *, honour_ranges: bool) -> None:
    destination = tmp_path / "model.ckpt"
    (tmp_path / "model.ckpt.part").write_bytes(CONTENT[:100])
    ensure_file(_remote(), destination, client=_serving(CONTENT, honour_ranges=honour_ranges))
    assert destination.read_bytes() == CONTENT


def test_keeps_no_file_whose_checksum_is_wrong(tmp_path: Path) -> None:
    destination = tmp_path / "model.ckpt"
    with pytest.raises(ChecksumError):
        ensure_file(_remote(), destination, client=_serving(b"tampered" * 1000))
    assert not destination.exists()
    assert not (tmp_path / "model.ckpt.part").exists()


def test_says_which_file_could_not_be_downloaded(tmp_path: Path) -> None:
    def refuse(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(httpx.codes.NOT_FOUND)

    refusing = httpx.Client(transport=httpx.MockTransport(refuse))
    with pytest.raises(DownloadError, match=r"model\.ckpt from models\.test"):
        ensure_file(_remote(), tmp_path / "model.ckpt", client=refusing)


def test_does_not_download_what_is_already_there(tmp_path: Path) -> None:
    destination = tmp_path / "model.ckpt"
    destination.write_bytes(CONTENT)
    unreachable = httpx.Client(transport=httpx.MockTransport(lambda _request: httpx.Response(500)))
    assert ensure_file(_remote(), destination, client=unreachable) == destination

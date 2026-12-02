"""Downloads model files once, resumably, and checks them against pinned checksums."""

import hashlib
from collections.abc import Callable
from pathlib import Path

import httpx
from pydantic import BaseModel, ConfigDict, HttpUrl

CHUNK_BYTES = 1024 * 1024
# Model hosts can be slow to answer, but a stalled transfer should not hang forever.
TIMEOUT_SECONDS = 60.0
PARTIAL_SUFFIX = ".part"


class RemoteFile(BaseModel):
    """A file to download, and what it must be once downloaded."""

    model_config = ConfigDict(frozen=True)

    url: HttpUrl
    sha256: str
    bytes: int


type Progress = Callable[[int, int], None]
"""Told how many bytes of how many are on disk, as a download goes."""


class ChecksumError(RuntimeError):
    """A downloaded file is not the one that was pinned."""


class DownloadError(OSError):
    """A file could not be downloaded: the host refused it or could not be reached."""


def ensure_file(
    remote: RemoteFile,
    destination: Path,
    progress: Progress | None = None,
    *,
    client: httpx.Client | None = None,
) -> Path:
    """`destination`, downloaded first unless it is already there.

    An interrupted download resumes where it stopped. The finished file only takes its
    final name once its checksum matches, so a file at `destination` is always whole.
    """
    if destination.exists():
        return destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + PARTIAL_SUFFIX)
    try:
        if client is not None:
            _download(client, remote, partial, progress)
        else:
            with httpx.Client(follow_redirects=True, timeout=TIMEOUT_SECONDS) as http:
                _download(http, remote, partial, progress)
    except httpx.HTTPError as error:
        message = f"Could not download {destination} from {remote.url.host}: {error}"
        raise DownloadError(message) from error
    digest = _sha256(partial)
    if digest != remote.sha256:
        partial.unlink()
        message = f"{destination.name} has checksum {digest}, expected {remote.sha256}."
        raise ChecksumError(message)
    partial.replace(destination)
    return destination


def is_pinned(path: Path, remote: RemoteFile) -> bool:
    """Whether the file at `path` is exactly the pinned one."""
    return path.stat().st_size == remote.bytes and _sha256(path) == remote.sha256


def _download(
    http: httpx.Client, remote: RemoteFile, partial: Path, progress: Progress | None
) -> None:
    done = partial.stat().st_size if partial.exists() else 0
    if done >= remote.bytes:
        return
    headers = {"Range": f"bytes={done}-"} if done else {}
    with http.stream("GET", str(remote.url), headers=headers) as response:
        response.raise_for_status()
        if response.status_code != httpx.codes.PARTIAL_CONTENT:
            # The host ignored the range and is sending the whole file again.
            done = 0
        with partial.open("ab" if done else "wb") as file:
            for chunk in response.iter_bytes(CHUNK_BYTES):
                file.write(chunk)
                done += len(chunk)
                if progress is not None:
                    progress(done, remote.bytes)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()

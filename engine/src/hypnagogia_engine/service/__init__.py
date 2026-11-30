"""The engine as a service for the desktop Atelier: JSON requests in, JSON events out."""

import io
import sys
from pathlib import Path

from hypnagogia_engine.catalog import load_catalog
from hypnagogia_engine.dreaming.dreamer import Dreamer, best_device
from hypnagogia_engine.service.server import Server, describe
from hypnagogia_engine.store import ModelStore

ENCODING = "utf-8"


def serve(models: Path) -> None:
    """Serve requests from standard input until it closes, with events on standard output."""
    requests = io.TextIOWrapper(sys.stdin.buffer, encoding=ENCODING)
    events = io.TextIOWrapper(sys.stdout.buffer, encoding=ENCODING, newline="\n")
    # Standard output carries the protocol alone: anything a library prints goes to the log.
    sys.stdout = sys.stderr
    server = Server(events)
    device = best_device()
    dreamer = Dreamer(
        load_catalog(), ModelStore(models), device, download_progress=server.report_download
    )
    server.run(requests, dreamer, describe(device))

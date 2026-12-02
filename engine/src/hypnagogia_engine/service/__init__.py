"""The engine as a service for the desktop Atelier: JSON requests in, JSON events out."""

import io
import logging
import sys
from pathlib import Path

from hypnagogia_engine.catalog import load_catalog
from hypnagogia_engine.dreaming.dreamer import Dreamer, best_device
from hypnagogia_engine.service.server import Server, describe
from hypnagogia_engine.store import ModelStore

ENCODING = "utf-8"


def serve(models: Path) -> None:
    """Serve requests from standard input until it closes, with events on standard output."""
    events = io.TextIOWrapper(sys.stdout.buffer, encoding=ENCODING, newline="\n")
    # Standard output carries the protocol alone: anything a library prints, and every
    # warning and failure logged, goes to standard error, the Atelier's log.
    sys.stdout = sys.stderr
    logging.basicConfig(stream=sys.stderr)
    server = Server(events)
    device = best_device()
    dreamer = Dreamer(
        load_catalog(), ModelStore(models), device, download_progress=server.report_download
    )
    server.run(sys.stdin.buffer, dreamer, describe(device))

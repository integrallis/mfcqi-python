"""Report storage."""

import logging
from datetime import date
from pathlib import Path

from render import Renderer

logger = logging.getLogger(__name__)


class ReportStore:
    """Stores rendered reports on disk."""

    def __init__(self, root: Path, renderer: Renderer) -> None:
        self._root = root
        self._renderer = renderer

    def save(self, name: str, day: date, rows: list[str]) -> Path:
        """Render and save a report."""
        target = self._path_for(name, day)
        target.write_text(self._renderer.render(rows))
        logger.info("saved %s", target)
        return target

    def load(self, name: str, day: date) -> str:
        """Load a saved report."""
        target = self._path_for(name, day)
        if not target.exists():
            raise ValueError("missing report")
        return target.read_text()

    def _path_for(self, name: str, day: date) -> Path:
        return self._root / (name + "-" + day.isoformat())

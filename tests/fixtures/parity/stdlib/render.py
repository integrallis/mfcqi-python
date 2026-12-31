"""Rendering."""


class Renderer:
    """Renders rows as text."""

    def __init__(self, separator: str) -> None:
        self._separator = separator

    def render(self, rows: list[str]) -> str:
        """Join rows, skipping blanks."""
        result = ""
        for row in rows:
            if row:
                result += row + self._separator
        return result

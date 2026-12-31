"""A class whose methods have nothing in common."""


class Toolbox:
    """Unrelated helpers sharing a name."""

    def __init__(self) -> None:
        self._total = 0
        self._title = "none"

    def add(self, amount: int) -> None:
        """Add to the total."""
        self._total += amount

    def shout(self) -> str:
        """Return the title in capitals."""
        return self._title.upper()

    def is_even(self, value: int) -> bool:
        """Check parity."""
        return value % 2 == 0

    def biggest(self, a: int, b: int) -> int:
        """Return the larger value."""
        return a if a > b else b

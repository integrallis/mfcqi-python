"""Money."""


class Money:
    """An amount in cents."""

    def __init__(self, cents: int) -> None:
        self._cents = cents

    def plus(self, cents: int) -> "Money":
        """Return a larger amount."""
        return Money(self._cents + cents)

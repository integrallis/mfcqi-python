"""Catalog items."""


class Item:
    """An item that can be stocked."""

    def __init__(self, sku: str, price: float) -> None:
        self.sku = sku
        self.price = price

    def discounted(self, rate: float) -> float:
        """Return the price after a discount."""
        if rate < 0 or rate > 1:
            raise ValueError("bad rate")
        return self.price * (1 - rate)

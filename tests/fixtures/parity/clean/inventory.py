"""Inventory tracking."""

from catalog import Item


class Inventory:
    """Tracks stock levels for items."""

    def __init__(self, capacity: int) -> None:
        self._capacity = capacity
        self._stock: dict[str, int] = {}

    def add(self, item: Item, quantity: int) -> None:
        """Add stock for an item."""
        self._check(quantity)
        current = self._stock.get(item.sku, 0)
        self._stock[item.sku] = current + quantity

    def remove(self, item: Item, quantity: int) -> None:
        """Remove stock for an item."""
        self._check(quantity)
        current = self._stock.get(item.sku, 0)
        if current < quantity:
            raise ValueError("insufficient stock")
        self._stock[item.sku] = current - quantity

    def total(self) -> int:
        """Return total units held."""
        result = 0
        for quantity in self._stock.values():
            result += quantity
        return result

    def _check(self, quantity: int) -> None:
        if quantity <= 0 or quantity > self._capacity:
            raise ValueError("bad quantity")

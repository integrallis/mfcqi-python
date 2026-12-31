"""Invoices."""

from shop.orders.order import Order
from shop.util.money import Money


class Invoice:
    """An invoice for an order."""

    def __init__(self, order: Order) -> None:
        self._order = order

    def total(self) -> Money:
        """Return the amount due."""
        return self._order.price().plus(5)

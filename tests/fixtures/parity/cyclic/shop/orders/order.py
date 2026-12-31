"""Orders."""

from shop.billing.invoice import Invoice
from shop.util.money import Money


class Order:
    """An order that knows how to bill itself."""

    def __init__(self, price: Money) -> None:
        self._price = price

    def price(self) -> Money:
        """Return the price."""
        return self._price

    def bill(self) -> Invoice:
        """Create the invoice."""
        return Invoice(self)

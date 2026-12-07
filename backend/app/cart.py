"""Immutable cart: every operation returns a new Cart."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Protocol


class LineSource(Protocol):
    """Anything purchasable: a catalogue Sellable (one variant) or a Product
    (its default variant)."""

    @property
    def sku(self) -> str: ...
    @property
    def name(self) -> str: ...
    @property
    def price_minor(self) -> int: ...
    @property
    def in_stock(self) -> bool: ...

MAX_QTY_PER_LINE = 10


class CartError(ValueError):
    pass


@dataclass(frozen=True)
class CartLine:
    sku: str
    name: str
    unit_price_minor: int
    quantity: int

    @property
    def total_minor(self) -> int:
        return self.unit_price_minor * self.quantity


@dataclass(frozen=True)
class Cart:
    lines: tuple[CartLine, ...] = ()

    @property
    def total_minor(self) -> int:
        return sum(line.total_minor for line in self.lines)

    def quantity_of(self, sku: str) -> int:
        return next((line.quantity for line in self.lines if line.sku == sku), 0)

    def add(self, product: LineSource, quantity: int = 1) -> Cart:
        if quantity < 1:
            raise CartError("quantity must be at least 1")
        if not product.in_stock:
            raise CartError(f"{product.name} is out of stock")
        new_qty = self.quantity_of(product.sku) + quantity
        if new_qty > MAX_QTY_PER_LINE:
            raise CartError(f"at most {MAX_QTY_PER_LINE} of one item per order")
        if self.quantity_of(product.sku):
            return Cart(
                tuple(
                    replace(line, quantity=new_qty) if line.sku == product.sku else line
                    for line in self.lines
                )
            )
        line = CartLine(product.sku, product.name, product.price_minor, quantity)
        return Cart((*self.lines, line))

    def remove(self, sku: str, quantity: int | None = None) -> Cart:
        current = self.quantity_of(sku)
        if not current:
            raise CartError(f"{sku} is not in the cart")
        if quantity is not None and quantity < 1:
            raise CartError("quantity must be at least 1")
        if quantity is None or quantity >= current:
            return Cart(tuple(line for line in self.lines if line.sku != sku))
        return Cart(
            tuple(
                replace(line, quantity=current - quantity) if line.sku == sku else line
                for line in self.lines
            )
        )

    def to_dict(self) -> dict:
        return {
            "lines": [
                {
                    "sku": line.sku,
                    "name": line.name,
                    "unit_price_minor": line.unit_price_minor,
                    "quantity": line.quantity,
                    "total_minor": line.total_minor,
                }
                for line in self.lines
            ],
            "total_minor": self.total_minor,
        }

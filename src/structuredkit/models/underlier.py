"""Underlier models for structured products."""

from __future__ import annotations

from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, model_validator

from .enums import ObservationType, UnderlierType


class UnderlierComponent(BaseModel):
    """A single component of a structured product's underlier.

    Args:
        reference: Human-readable identifier, e.g. "SPX", "AAPL".
        asset_class: Asset class string, e.g. "equity_index", "single_stock".
        initial_level: The initial fixing level used for performance calculations.
        weight: Component weight for basket products. Defaults to 1.0 for single underliers.
        ticker: Optional Bloomberg/Reuters ticker symbol.
        exchange: Optional exchange where the underlier trades.

    Example:
        >>> comp = UnderlierComponent(
        ...     reference="SPX",
        ...     asset_class="equity_index",
        ...     initial_level=Decimal("4500.00"),
        ... )
    """

    reference: str
    asset_class: str
    initial_level: Decimal
    weight: Decimal = Decimal("1.0")
    ticker: Optional[str] = None
    exchange: Optional[str] = None


class Underlier(BaseModel):
    """The underlier specification for a structured product.

    Args:
        type: Whether this is a single underlier, basket, or worst-of basket.
        components: List of underlier components.
        observation_type: Whether prices are observed at closing or intraday.

    Example:
        >>> u = Underlier(
        ...     type=UnderlierType.single,
        ...     components=[UnderlierComponent(
        ...         reference="SPX",
        ...         asset_class="equity_index",
        ...         initial_level=Decimal("4500.00"),
        ...     )],
        ... )
    """

    type: UnderlierType
    components: List[UnderlierComponent]
    observation_type: ObservationType = ObservationType.closing

    @model_validator(mode="after")
    def check_basket_weights(self) -> "Underlier":
        """Validate that basket/worst-of component weights sum to 1.0."""
        if self.type in (UnderlierType.basket, UnderlierType.worst_of):
            total = sum(c.weight for c in self.components)
            if abs(total - Decimal("1.0")) > Decimal("0.001"):
                raise ValueError(
                    f"Basket weights sum to {total}, must sum to 1.0"
                )
        return self

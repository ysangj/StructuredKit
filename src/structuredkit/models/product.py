"""Top-level StructuredProduct model."""

from __future__ import annotations

import json
import uuid
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, Optional

from pydantic import BaseModel, ConfigDict, Field

from .autocall_schedule import AutocallSchedule
from .coupon_schedule import CouponSchedule
from .enums import ProductType
from .payoff import PayoffStructure
from .underlier import Underlier

if TYPE_CHECKING:
    from ..validation.result import ValidationResult


class StructuredProduct(BaseModel):
    """Top-level model representing a complete structured financial product.

    This model captures all economic terms required to describe, validate,
    and compute lifecycle events for a structured note, MLCD, or related product.

    Args:
        product_id: Unique identifier (UUID4 auto-generated if not provided).
        cusip: CUSIP identifier, 9-character alphanumeric string (optional).
        isin: ISIN identifier, 12-character alphanumeric string (optional).
        issuer: Name of the issuing financial institution.
        product_name: Human-readable name of the product.
        product_type: The structural type of the product.
        trade_date: Date the terms were agreed.
        issue_date: Date the product was issued / investor funded.
        final_valuation_date: Last date on which performance is measured.
        maturity_date: Date principal and final payment are made to investors.
        currency: ISO 4217 currency code. Defaults to "USD".
        denomination: Minimum face value per note. Defaults to 1000.
        issue_price: Price per unit of denomination at issuance. Defaults to 100.
        underlier: The underlier specification.
        payoff: The payoff structure at maturity.
        coupon: Optional coupon schedule for income-bearing products.
        autocall: Optional autocall schedule for early redemption features.
        offering_type: Regulatory offering type, e.g. "registered", "144a".
        prospectus_url: URL to the full prospectus / offering memorandum.
        term_sheet_url: URL to the term sheet.

    Example:
        >>> from datetime import date
        >>> from decimal import Decimal
        >>> product = StructuredProduct(
        ...     issuer="Example Bank",
        ...     product_name="S&P 500 Buffered Note",
        ...     product_type=ProductType.buffered_note,
        ...     trade_date=date(2025, 1, 15),
        ...     issue_date=date(2025, 1, 22),
        ...     final_valuation_date=date(2028, 1, 15),
        ...     maturity_date=date(2028, 1, 22),
        ...     underlier=...,
        ...     payoff=...,
        ... )
    """

    model_config = ConfigDict(
        json_encoders={Decimal: str, date: str},
    )

    product_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    cusip: Optional[str] = None
    isin: Optional[str] = None
    issuer: str
    product_name: str
    product_type: ProductType
    trade_date: date
    issue_date: date
    final_valuation_date: date
    maturity_date: date
    currency: str = "USD"
    denomination: Decimal = Decimal("1000")
    issue_price: Decimal = Decimal("100")
    underlier: Underlier
    payoff: PayoffStructure
    coupon: Optional[CouponSchedule] = None
    autocall: Optional[AutocallSchedule] = None
    offering_type: str = "registered"
    prospectus_url: Optional[str] = None
    term_sheet_url: Optional[str] = None

    def to_json(self, filepath: str) -> None:
        """Serialize this product to a JSON file.

        Args:
            filepath: Absolute or relative path to the output file.

        Example:
            >>> product.to_json("/tmp/my_product.json")
        """
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(self.model_dump_json(indent=2))

    def to_json_string(self) -> str:
        """Serialize this product to a JSON string.

        Returns:
            A JSON-encoded string representation of this product.

        Example:
            >>> s = product.to_json_string()
            >>> assert '"issuer"' in s
        """
        return self.model_dump_json(indent=2)

    @classmethod
    def from_json(cls, filepath: str) -> "StructuredProduct":
        """Load a StructuredProduct from a JSON file.

        Args:
            filepath: Path to the JSON file.

        Returns:
            A validated StructuredProduct instance.

        Example:
            >>> product = StructuredProduct.from_json("/tmp/my_product.json")
        """
        with open(filepath, "r", encoding="utf-8") as f:
            return cls.model_validate_json(f.read())

    @classmethod
    def from_json_string(cls, s: str) -> "StructuredProduct":
        """Load a StructuredProduct from a JSON string.

        Args:
            s: JSON-encoded string.

        Returns:
            A validated StructuredProduct instance.

        Example:
            >>> product = StructuredProduct.from_json_string(json_str)
        """
        return cls.model_validate_json(s)

    @classmethod
    def from_dict(cls, d: dict) -> "StructuredProduct":
        """Load a StructuredProduct from a plain Python dictionary.

        Args:
            d: Dictionary of product fields.

        Returns:
            A validated StructuredProduct instance.

        Example:
            >>> product = StructuredProduct.from_dict({"issuer": "...", ...})
        """
        return cls.model_validate(d)

    def validate_product(self) -> "ValidationResult":
        """Run validation checks on this product and return a ValidationResult.

        Calls the Validator engine to perform cross-field consistency checks,
        completeness checks, and product-type-specific rule validation.

        Returns:
            A ValidationResult with lists of errors, warnings, and info items.

        Example:
            >>> result = product.validate_product()
            >>> if not result.valid:
            ...     print(result.summary())
        """
        from ..validation.validator import Validator

        return Validator.check(self)

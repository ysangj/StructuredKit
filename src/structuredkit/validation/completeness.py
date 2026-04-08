"""Completeness checks for structured products.

These checks verify that product-type-specific required fields are present.
For example, an autocallable note must have an autocall schedule, and a
principal-protected note must have protection_type=full.
"""

from __future__ import annotations

from typing import List, TYPE_CHECKING

from .result import ValidationItem, Severity

if TYPE_CHECKING:
    from ..models.product import StructuredProduct


def check_completeness(product: "StructuredProduct") -> List[ValidationItem]:
    """Run all product-type-specific completeness checks.

    Args:
        product: The StructuredProduct to validate.

    Returns:
        List of ValidationItems for any missing required fields or
        product-type-specific misconfigurations.
    """
    items: List[ValidationItem] = []

    from structuredkit.models.enums import ProductType, ProtectionType, UnderlierType

    pt = product.product_type

    # Autocallable products must have an autocall schedule
    if pt in (
        ProductType.autocallable_note,
        ProductType.step_down_autocallable,
        ProductType.memory_coupon_note,
    ):
        if product.autocall is None:
            items.append(ValidationItem(
                Severity.ERROR,
                f"{pt.value} must have an autocall schedule",
                "autocall",
            ))

    # Contingent coupon products must have a coupon schedule
    if pt in (
        ProductType.contingent_coupon_note,
        ProductType.autocallable_note,
        ProductType.step_down_autocallable,
        ProductType.memory_coupon_note,
    ):
        if product.coupon is None:
            items.append(ValidationItem(
                Severity.ERROR,
                f"{pt.value} must have a coupon schedule",
                "coupon",
            ))
        elif pt == ProductType.contingent_coupon_note and product.coupon.barrier is None:
            items.append(ValidationItem(
                Severity.ERROR,
                "contingent_coupon_note coupon must have a barrier defined",
                "coupon.barrier",
            ))

    # Barrier-type products must specify barrier_type
    if pt in (ProductType.worst_of_barrier_note, ProductType.reverse_convertible):
        if product.payoff.barrier_type is None:
            items.append(ValidationItem(
                Severity.ERROR,
                f"{pt.value} must have barrier_type set in payoff",
                "payoff.barrier_type",
            ))

    # Principal-protected and MLCD products must use full protection
    if pt in (ProductType.principal_protected_note, ProductType.market_linked_cd):
        if product.payoff.protection_type != ProtectionType.full:
            items.append(ValidationItem(
                Severity.ERROR,
                f"{pt.value} must have protection_type=full",
                "payoff.protection_type",
            ))

    # Worst-of products must have more than one underlier component
    if pt == ProductType.worst_of_barrier_note or product.payoff.worst_of:
        if len(product.underlier.components) <= 1:
            items.append(ValidationItem(
                Severity.ERROR,
                "worst-of products must have more than 1 underlier component",
                "underlier.components",
            ))

    # Memory coupon note should have coupon.memory=True
    if pt == ProductType.memory_coupon_note:
        if product.coupon is not None and not product.coupon.memory:
            items.append(ValidationItem(
                Severity.WARNING,
                "memory_coupon_note has coupon.memory=False — did you mean to enable memory?",
                "coupon.memory",
            ))

    # Step-down autocallable should have autocall.step_down=True
    if pt == ProductType.step_down_autocallable:
        if product.autocall is not None and not product.autocall.step_down:
            items.append(ValidationItem(
                Severity.WARNING,
                "step_down_autocallable has autocall.step_down=False — step_down_schedule will be ignored",
                "autocall.step_down",
            ))

    return items

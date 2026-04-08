"""Cross-field consistency checks for structured products.

Each function takes a StructuredProduct and returns a list of ValidationItems.
These checks verify that fields are internally consistent — for example, that
dates are in the correct order, levels are in the correct range, etc.
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import List, TYPE_CHECKING

from .result import ValidationItem, Severity

if TYPE_CHECKING:
    from ..models.product import StructuredProduct


def check_date_order(product: "StructuredProduct") -> List[ValidationItem]:
    """Verify that issue_date, final_valuation_date, and maturity_date are in correct order.

    Args:
        product: The StructuredProduct to check.

    Returns:
        List of ValidationItems describing any date ordering violations.
    """
    items: List[ValidationItem] = []

    if product.maturity_date <= product.issue_date:
        items.append(ValidationItem(
            Severity.ERROR,
            "maturity_date must be after issue_date",
            "maturity_date",
        ))

    if product.final_valuation_date > product.maturity_date:
        items.append(ValidationItem(
            Severity.ERROR,
            "final_valuation_date must be on or before maturity_date",
            "final_valuation_date",
        ))

    if product.final_valuation_date < product.issue_date:
        items.append(ValidationItem(
            Severity.ERROR,
            "final_valuation_date must be on or after issue_date",
            "final_valuation_date",
        ))

    return items


def check_coupon_dates(product: "StructuredProduct") -> List[ValidationItem]:
    """Verify coupon observation dates fall within the product life.

    Args:
        product: The StructuredProduct to check.

    Returns:
        List of ValidationItems for any out-of-range coupon observation dates.
    """
    items: List[ValidationItem] = []

    if product.coupon is None:
        return items

    for d in product.coupon.observation_dates:
        if d < product.issue_date or d > product.final_valuation_date:
            items.append(ValidationItem(
                Severity.ERROR,
                (
                    f"Coupon observation date {d} is outside product life "
                    f"({product.issue_date} to {product.final_valuation_date})"
                ),
                "coupon.observation_dates",
            ))

    return items


def check_autocall_dates(product: "StructuredProduct") -> List[ValidationItem]:
    """Verify autocall observation dates and non-call period are valid.

    Args:
        product: The StructuredProduct to check.

    Returns:
        List of ValidationItems for any autocall scheduling violations.
    """
    items: List[ValidationItem] = []

    if product.autocall is None:
        return items

    for d in product.autocall.observation_dates:
        if d < product.issue_date or d > product.final_valuation_date:
            items.append(ValidationItem(
                Severity.ERROR,
                f"Autocall observation date {d} is outside product life",
                "autocall.observation_dates",
            ))

    if product.autocall.first_observation < product.issue_date:
        items.append(ValidationItem(
            Severity.ERROR,
            "autocall.first_observation cannot be before issue_date",
            "autocall.first_observation",
        ))

    # Warn when non-call period is unusually short (< 90 days)
    if product.autocall.first_observation < product.issue_date + timedelta(days=90):
        items.append(ValidationItem(
            Severity.WARNING,
            "Non-call period is less than 90 days — this is unusually short",
            "autocall.first_observation",
        ))

    return items


def check_protection_level(product: "StructuredProduct") -> List[ValidationItem]:
    """Check that protection_level is in the expected 0–1 decimal range.

    Provides a helpful hint when a value > 1 is detected (likely entered as a
    percentage rather than a decimal).

    Args:
        product: The StructuredProduct to check.

    Returns:
        List of ValidationItems for any protection_level violations.
    """
    items: List[ValidationItem] = []

    pl = product.payoff.protection_level
    if pl is None:
        return items

    if pl > Decimal("1"):
        items.append(ValidationItem(
            Severity.ERROR,
            (
                f"protection_level of {pl} detected — did you mean {pl / 100}? "
                "StructuredKit uses decimals between 0 and 1"
            ),
            "payoff.protection_level",
        ))
    elif pl < Decimal("0"):
        items.append(ValidationItem(
            Severity.ERROR,
            "protection_level must be between 0 and 1",
            "payoff.protection_level",
        ))
    elif pl > Decimal("0.95"):
        items.append(ValidationItem(
            Severity.WARNING,
            (
                f"protection_level of {pl} is very high — consider using "
                "protection_type=full for principal-protected notes"
            ),
            "payoff.protection_level",
        ))

    return items


def check_coupon_barrier(product: "StructuredProduct") -> List[ValidationItem]:
    """Check that coupon.barrier is in the expected 0–1 decimal range.

    Also warns when the coupon barrier is below the protection_level, which
    can lead to counterintuitive situations where the coupon pays even when
    principal is at risk.

    Args:
        product: The StructuredProduct to check.

    Returns:
        List of ValidationItems for any coupon barrier violations.
    """
    items: List[ValidationItem] = []

    if product.coupon is None or product.coupon.barrier is None:
        return items

    b = product.coupon.barrier

    if b > Decimal("1"):
        items.append(ValidationItem(
            Severity.ERROR,
            (
                f"coupon.barrier of {b} detected — did you mean {b / 100}? "
                "StructuredKit uses decimals between 0 and 1"
            ),
            "coupon.barrier",
        ))
    elif b < Decimal("0"):
        items.append(ValidationItem(
            Severity.ERROR,
            "coupon.barrier must be between 0 and 1",
            "coupon.barrier",
        ))

    # Warn when coupon barrier is below protection_level
    pl = product.payoff.protection_level
    if pl is not None and b < pl:
        items.append(ValidationItem(
            Severity.WARNING,
            (
                f"coupon.barrier ({b}) is below protection_level ({pl}) — "
                "coupon may pay when principal is at risk"
            ),
            "coupon.barrier",
        ))

    return items


def check_autocall_trigger(product: "StructuredProduct") -> List[ValidationItem]:
    """Verify that the autocall trigger level is greater than zero.

    Args:
        product: The StructuredProduct to check.

    Returns:
        List of ValidationItems if trigger_level is invalid.
    """
    items: List[ValidationItem] = []

    if product.autocall is None:
        return items

    if product.autocall.trigger_level <= Decimal("0"):
        items.append(ValidationItem(
            Severity.ERROR,
            "autocall.trigger_level must be greater than 0",
            "autocall.trigger_level",
        ))

    return items


def check_basket_weights(product: "StructuredProduct") -> List[ValidationItem]:
    """Check that basket/worst-of underlier component weights sum to 1.0.

    Args:
        product: The StructuredProduct to check.

    Returns:
        List of ValidationItems if weights do not sum to 1.0.
    """
    items: List[ValidationItem] = []

    from structuredkit.models.enums import UnderlierType

    underlier = product.underlier
    if underlier.type in (UnderlierType.basket, UnderlierType.worst_of):
        total = sum(c.weight for c in underlier.components)
        if abs(total - Decimal("1.0")) > Decimal("0.001"):
            items.append(ValidationItem(
                Severity.ERROR,
                f"Basket underlier weights sum to {total}, must sum to 1.0",
                "underlier.components",
            ))

    return items


def check_cap_level(product: "StructuredProduct") -> List[ValidationItem]:
    """Warn when cap_level is very low, which would severely limit upside.

    Args:
        product: The StructuredProduct to check.

    Returns:
        List of ValidationItems if cap_level is unusually low.
    """
    items: List[ValidationItem] = []

    cap = product.payoff.cap_level
    if cap is not None and cap < Decimal("1.05"):
        items.append(ValidationItem(
            Severity.WARNING,
            f"cap_level of {cap} is very low — this severely limits upside",
            "payoff.cap_level",
        ))

    return items


def run_all_consistency_checks(product: "StructuredProduct") -> List[ValidationItem]:
    """Run all cross-field consistency checks on the given product.

    Args:
        product: The StructuredProduct to validate.

    Returns:
        Combined list of all ValidationItems from every consistency check.
    """
    items: List[ValidationItem] = []
    items.extend(check_date_order(product))
    items.extend(check_coupon_dates(product))
    items.extend(check_autocall_dates(product))
    items.extend(check_protection_level(product))
    items.extend(check_coupon_barrier(product))
    items.extend(check_autocall_trigger(product))
    items.extend(check_basket_weights(product))
    items.extend(check_cap_level(product))
    return items

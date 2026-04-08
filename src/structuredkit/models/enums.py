"""Shared enums for StructuredKit models."""

from __future__ import annotations

from enum import Enum


class ProductType(str, Enum):
    """Types of structured financial products."""

    buffered_note = "buffered_note"
    autocallable_note = "autocallable_note"
    reverse_convertible = "reverse_convertible"
    principal_protected_note = "principal_protected_note"
    market_linked_cd = "market_linked_cd"
    worst_of_barrier_note = "worst_of_barrier_note"
    digital_note = "digital_note"
    contingent_coupon_note = "contingent_coupon_note"
    leveraged_buffered_note = "leveraged_buffered_note"
    step_down_autocallable = "step_down_autocallable"
    memory_coupon_note = "memory_coupon_note"
    equity_linked_note = "equity_linked_note"
    range_accrual_note = "range_accrual_note"
    dual_index_basket_note = "dual_index_basket_note"
    uncapped_buffered_note = "uncapped_buffered_note"


class UnderlierType(str, Enum):
    """Type of underlier for a structured product."""

    single = "single"
    basket = "basket"
    worst_of = "worst_of"


class ProtectionType(str, Enum):
    """Type of principal protection on downside."""

    full = "full"
    buffer = "buffer"
    barrier = "barrier"
    none = "none"


class CouponType(str, Enum):
    """Type of coupon payment structure."""

    fixed = "fixed"
    contingent = "contingent"
    memory = "memory"
    range_accrual = "range_accrual"


class SettlementType(str, Enum):
    """Settlement method at maturity or autocall."""

    cash = "cash"
    physical = "physical"


class BarrierObservationType(str, Enum):
    """How barrier breaches are observed."""

    european = "european"
    american = "american"


class ObservationType(str, Enum):
    """Price observation timing."""

    closing = "closing"
    intraday = "intraday"

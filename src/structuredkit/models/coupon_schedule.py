"""Coupon schedule models for structured products."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, field_validator

from .enums import CouponType


class CouponSchedule(BaseModel):
    """Defines the coupon payment structure and schedule.

    Args:
        type: Type of coupon (fixed, contingent, memory, range_accrual).
        annualized_rate: Annual coupon rate expressed as a decimal (e.g. 0.08 = 8% p.a.).
        frequency: Payment frequency string: "quarterly", "monthly", "semi-annual", "annual".
        day_count: Day count convention for accrual, default "30/360".
        barrier: Coupon observation barrier as a decimal (0 to 1). Coupon pays only
            if underlier is at or above this level on the observation date.
        barrier_observation: Description of how the barrier is observed
            (e.g. "closing", "intraday").
        memory: Whether unpaid coupons accumulate and are paid when barrier is
            next met (memory coupon feature).
        observation_dates: Dates on which coupon conditions are evaluated.
        payment_dates: Dates on which coupon payments are made.
        payment_delay_days: Business day delay between observation and payment.

    Example:
        >>> schedule = CouponSchedule(
        ...     type=CouponType.contingent,
        ...     annualized_rate=Decimal("0.10"),
        ...     frequency="quarterly",
        ...     barrier=Decimal("0.70"),
        ...     observation_dates=[date(2025, 3, 31)],
        ...     payment_dates=[date(2025, 4, 2)],
        ... )
    """

    type: CouponType
    annualized_rate: Decimal
    frequency: str
    day_count: str = "30/360"
    barrier: Optional[Decimal] = None
    barrier_observation: Optional[str] = None
    memory: bool = False
    observation_dates: List[date]
    payment_dates: List[date]
    payment_delay_days: int = 2

    @field_validator("barrier")
    @classmethod
    def validate_barrier(cls, v: Optional[Decimal]) -> Optional[Decimal]:
        """Barrier must be between 0 and 1 if provided."""
        if v is not None and not (Decimal("0") <= v <= Decimal("1")):
            raise ValueError(
                f"barrier must be between 0 and 1, got {v}"
            )
        return v

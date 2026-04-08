"""Autocall schedule models for structured products."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import List, Optional, Tuple

from pydantic import BaseModel


class AutocallSchedule(BaseModel):
    """Defines autocall (early redemption) observation schedule and trigger conditions.

    An autocall terminates the product early when the underlier is at or above
    the trigger level on a scheduled observation date. The investor receives
    principal plus any applicable call premium.

    Args:
        trigger_level: The underlier level (as decimal relative to initial) at or above
            which the product autocalls. E.g. 1.00 = 100% of initial level.
        trigger_type: Comparison type, typically "at_or_above".
        observation_frequency: How often autocall dates occur, e.g. "quarterly", "monthly".
        observation_dates: Specific dates on which autocall triggers are evaluated.
        call_premium_type: How the call premium is structured:
            "fixed" - same premium at every observation date,
            "accreting" - premium increases over time,
            "none" - no call premium (par only).
        call_premium: Fixed or per-period call premium rate as a decimal.
        step_down: Whether the trigger level decreases over time.
        step_down_schedule: List of (date, trigger_level) pairs defining when
            the trigger level steps down to a lower value.
        first_observation: The first date on which an autocall trigger can occur.
            Products typically have a non-call period before this date.

    Example:
        >>> schedule = AutocallSchedule(
        ...     trigger_level=Decimal("1.00"),
        ...     observation_frequency="quarterly",
        ...     observation_dates=[date(2025, 3, 31), date(2025, 6, 30)],
        ...     call_premium_type="fixed",
        ...     call_premium=Decimal("0.02"),
        ...     first_observation=date(2025, 3, 31),
        ... )
    """

    trigger_level: Decimal
    trigger_type: str = "at_or_above"
    observation_frequency: str
    observation_dates: List[date]
    call_premium_type: str
    call_premium: Optional[Decimal] = None
    step_down: bool = False
    step_down_schedule: Optional[List[Tuple[date, Decimal]]] = None
    first_observation: date

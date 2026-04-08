from __future__ import annotations
from decimal import Decimal
from datetime import date
from typing import Dict, TYPE_CHECKING
from .events import CouponObservation
if TYPE_CHECKING:
    from structuredkit.models.product import StructuredProduct

FREQUENCY_PERIODS = {
    "monthly": 12,
    "quarterly": 4,
    "semi-annual": 2,
    "annual": 1,
}

class CouponEngine:
    """
    Stateful engine for coupon observation logic.

    Must be stateful for memory coupons — tracks accumulated unpaid amounts.
    Create a new instance per product lifecycle run.
    """

    def __init__(self):
        self._accumulated_unpaid: Decimal = Decimal("0")

    def observe(
        self,
        product: "StructuredProduct",
        observation_date: date,
        underlier_levels: Dict[str, Decimal],
    ) -> CouponObservation:
        """
        Evaluate a single coupon observation date.

        Args:
            product: The StructuredProduct being evaluated
            observation_date: The date of this observation
            underlier_levels: Dict mapping underlier reference to current price level

        Returns:
            CouponObservation with coupon_amount (0 if not paid)
        """
        from structuredkit.models.enums import CouponType

        schedule = product.coupon
        if schedule is None:
            raise ValueError("Product has no coupon schedule")

        # Calculate performance for each component
        components = product.underlier.components
        underlier_performance = {}
        for comp in components:
            current = underlier_levels.get(comp.reference)
            if current is None:
                raise ValueError(f"Missing market data for underlier: {comp.reference}")
            underlier_performance[comp.reference] = current / comp.initial_level

        # Worst-of: use minimum performance
        worst_performance = min(underlier_performance.values())

        # Periods per year
        periods_per_year = FREQUENCY_PERIODS.get(schedule.frequency, 4)

        # Base coupon amount per period
        per_period_amount = product.denomination * (schedule.annualized_rate / Decimal(str(periods_per_year)))

        # Determine barrier and whether it's met
        barrier_level = schedule.barrier
        barrier_met = True  # fixed coupons always "meet" the barrier

        if schedule.type in (CouponType.contingent, CouponType.memory):
            if barrier_level is not None:
                barrier_met = worst_performance >= barrier_level
            else:
                barrier_met = True

        # Calculate coupon amount based on type
        if schedule.type == CouponType.fixed:
            coupon_amount = per_period_amount
            accumulated_paid = Decimal("0")
        elif schedule.type == CouponType.contingent:
            coupon_amount = per_period_amount if barrier_met else Decimal("0")
            accumulated_paid = Decimal("0")
        elif schedule.type == CouponType.memory:
            if barrier_met:
                # Pay current period + all accumulated unpaid
                coupon_amount = per_period_amount + self._accumulated_unpaid
                accumulated_paid = self._accumulated_unpaid
                self._accumulated_unpaid = Decimal("0")
            else:
                # Add this period to unpaid
                self._accumulated_unpaid += per_period_amount
                coupon_amount = Decimal("0")
                accumulated_paid = Decimal("0")
        else:
            # range_accrual and others: treat as fixed for now
            coupon_amount = per_period_amount
            accumulated_paid = Decimal("0")

        return CouponObservation(
            date=observation_date,
            observation_date=observation_date,
            underlier_levels=underlier_levels,
            underlier_performance=underlier_performance,
            barrier_level=barrier_level,
            barrier_met=barrier_met,
            coupon_amount=coupon_amount,
            accumulated_unpaid=self._accumulated_unpaid,
        )

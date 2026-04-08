from __future__ import annotations
from decimal import Decimal
from datetime import date
from typing import Dict, Optional, TYPE_CHECKING
from .events import AutocallResult
if TYPE_CHECKING:
    from structuredkit.models.product import StructuredProduct

FREQUENCY_PERIODS = {
    "monthly": 12,
    "quarterly": 4,
    "semi-annual": 2,
    "annual": 1,
}

class AutocallEngine:
    """
    Stateful engine for autocall evaluation.

    Tracks the number of periods elapsed for accreting premium calculation.
    Create a new instance per product lifecycle run.
    """

    def __init__(self):
        self._periods_elapsed: int = 0

    def evaluate(
        self,
        product: "StructuredProduct",
        observation_date: date,
        underlier_levels: Dict[str, Decimal],
    ) -> AutocallResult:
        """
        Evaluate a single autocall observation date.

        Args:
            product: The StructuredProduct
            observation_date: The date of this observation
            underlier_levels: Dict mapping underlier reference to current price

        Returns:
            AutocallResult with triggered=True/False and redemption_amount if triggered
        """
        schedule = product.autocall
        if schedule is None:
            raise ValueError("Product has no autocall schedule")

        self._periods_elapsed += 1

        # Respect non-call period
        if observation_date < schedule.first_observation:
            return AutocallResult(
                date=observation_date,
                observation_date=observation_date,
                underlier_levels=underlier_levels,
                underlier_performance={},
                trigger_level=schedule.trigger_level,
                triggered=False,
                redemption_amount=None,
            )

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

        # Determine effective trigger level (step-down)
        effective_trigger = schedule.trigger_level
        if schedule.step_down and schedule.step_down_schedule:
            # Find the applicable trigger for this date
            # step_down_schedule is List[Tuple[date, Decimal]]
            # Use the trigger for the most recent date <= observation_date
            applicable = [(d, t) for d, t in schedule.step_down_schedule if d <= observation_date]
            if applicable:
                effective_trigger = applicable[-1][1]

        # Check trigger condition
        if schedule.trigger_type == "at_or_above":
            triggered = worst_performance >= effective_trigger
        elif schedule.trigger_type == "above":
            triggered = worst_performance > effective_trigger
        else:
            triggered = worst_performance >= effective_trigger

        redemption_amount = None
        if triggered:
            # Calculate redemption amount
            premium = Decimal("0")
            if schedule.call_premium_type == "fixed" and schedule.call_premium is not None:
                premium = schedule.call_premium
            elif schedule.call_premium_type == "accreting" and schedule.call_premium is not None:
                # Premium accretes: call_premium per period * periods elapsed
                premium = schedule.call_premium * Decimal(str(self._periods_elapsed))
            redemption_amount = product.denomination * (Decimal("1") + premium)

        return AutocallResult(
            date=observation_date,
            observation_date=observation_date,
            underlier_levels=underlier_levels,
            underlier_performance=underlier_performance,
            trigger_level=effective_trigger,
            triggered=triggered,
            redemption_amount=redemption_amount,
        )

from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Dict, Optional, TYPE_CHECKING
if TYPE_CHECKING:
    from structuredkit.models.product import StructuredProduct

@dataclass
class BarrierStatus:
    """Result of barrier evaluation."""
    breached: bool
    breach_date: Optional[date] = None
    underlier_level_at_breach: Optional[Decimal] = None

class BarrierEngine:
    """Evaluates barrier conditions for structured products."""

    @staticmethod
    def _worst_performance(product, levels: Dict[str, Decimal]) -> tuple[str, Decimal]:
        """Return (reference, performance_decimal) for the worst-performing underlier."""
        components = product.underlier.components
        worst_ref = None
        worst_perf = None
        for comp in components:
            current = levels.get(comp.reference)
            if current is None:
                raise ValueError(f"Missing market data for underlier: {comp.reference}")
            perf = current / comp.initial_level
            if worst_perf is None or perf < worst_perf:
                worst_perf = perf
                worst_ref = comp.reference
        return worst_ref, worst_perf

    @staticmethod
    def check_european(
        product: "StructuredProduct",
        final_underlier_levels: Dict[str, Decimal],
    ) -> BarrierStatus:
        """
        Check European barrier: only evaluated at final valuation date.

        Returns BarrierStatus(breached=True) if worst underlier is BELOW barrier.
        Barrier NOT breached if underlier is AT OR ABOVE barrier.
        """
        barrier = product.payoff.protection_level
        if barrier is None:
            return BarrierStatus(breached=False)

        _, worst_perf = BarrierEngine._worst_performance(product, final_underlier_levels)

        # At or above barrier = NOT breached
        if worst_perf >= barrier:
            return BarrierStatus(breached=False)
        else:
            # Find the actual level (for the worst performer)
            components = product.underlier.components
            worst_level = None
            for comp in components:
                current = final_underlier_levels.get(comp.reference)
                perf = current / comp.initial_level
                if perf == worst_perf:
                    worst_level = current
                    break
            return BarrierStatus(
                breached=True,
                breach_date=product.final_valuation_date,
                underlier_level_at_breach=worst_level,
            )

    @staticmethod
    def check_american(
        product: "StructuredProduct",
        underlier_timeseries: Dict[date, Dict[str, Decimal]],
    ) -> BarrierStatus:
        """
        Check American barrier: checked every date in the timeseries.
        If any date has worst underlier below barrier, barrier is breached.
        Records the first breach date.
        """
        barrier = product.payoff.protection_level
        if barrier is None:
            return BarrierStatus(breached=False)

        for obs_date in sorted(underlier_timeseries.keys()):
            levels = underlier_timeseries[obs_date]
            _, worst_perf = BarrierEngine._worst_performance(product, levels)

            if worst_perf < barrier:
                # Find the actual level
                worst_level = None
                for comp in product.underlier.components:
                    current = levels.get(comp.reference)
                    perf = current / comp.initial_level
                    if perf == worst_perf:
                        worst_level = current
                        break
                return BarrierStatus(
                    breached=True,
                    breach_date=obs_date,
                    underlier_level_at_breach=worst_level,
                )

        return BarrierStatus(breached=False)

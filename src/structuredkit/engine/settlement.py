from __future__ import annotations
from decimal import Decimal
from typing import Dict, TYPE_CHECKING
from .barrier import BarrierStatus
from .events import MaturitySettlement
if TYPE_CHECKING:
    from structuredkit.models.product import StructuredProduct

class SettlementEngine:
    """Calculates maturity settlement payouts for structured products."""

    @staticmethod
    def calculate(
        product: "StructuredProduct",
        final_underlier_levels: Dict[str, Decimal],
        barrier_status: BarrierStatus,
    ) -> MaturitySettlement:
        """
        Calculate the final payout at maturity.

        Implements settlement formulas for:
        - Buffered notes
        - Barrier notes (European and American)
        - Principal protected / MLCD
        - Digital notes
        - No protection (equity-linked)

        WORST-OF: always uses worst-performing underlier's return.
        """
        from structuredkit.models.enums import ProductType, ProtectionType

        # Calculate returns for all underliers
        components = product.underlier.components
        underlier_returns = {}
        for comp in components:
            final = final_underlier_levels.get(comp.reference)
            if final is None:
                raise ValueError(f"Missing final level for {comp.reference}")
            underlier_returns[comp.reference] = (final / comp.initial_level) - Decimal("1")

        # Get worst-performing return (for worst-of) or single return
        worst_return = min(underlier_returns.values())

        payoff = product.payoff
        denom = product.denomination
        participation = payoff.participation_rate
        cap = payoff.cap_level
        pt = payoff.protection_type

        protection_applied = False
        cap_applied = False
        payout_amount = denom

        if pt == ProtectionType.full:
            # Principal protected / MLCD
            # payout = denomination * (1 + max(0, return * participation))
            upside = worst_return * participation
            if upside < Decimal("0"):
                upside = Decimal("0")
                protection_applied = True
            if cap is not None:
                max_return = cap - Decimal("1")
                if upside > max_return:
                    upside = max_return
                    cap_applied = True
            payout_amount = denom * (Decimal("1") + upside)

        elif pt == ProtectionType.buffer:
            buffer_size = Decimal("1") - (payoff.protection_level or Decimal("0"))
            if worst_return >= Decimal("0"):
                # Positive return
                upside = worst_return * participation
                if cap is not None:
                    max_return = cap - Decimal("1")
                    if upside > max_return:
                        upside = max_return
                        cap_applied = True
                payout_amount = denom * (Decimal("1") + upside)
            elif abs(worst_return) <= buffer_size:
                # Within buffer, fully protected
                payout_amount = denom
                protection_applied = True
            else:
                # Beyond buffer, lose 1:1 (or leveraged) after buffer exhausted
                beyond_buffer = worst_return + buffer_size  # negative
                payout_amount = denom * (Decimal("1") + beyond_buffer * payoff.downside_leverage)
                protection_applied = True

        elif pt == ProtectionType.barrier:
            if barrier_status.breached:
                # Full downside from initial level (not from barrier)
                payout_amount = denom * (Decimal("1") + worst_return)
            else:
                # Barrier not breached: full principal back
                payout_amount = denom
                protection_applied = True
            # Upside (if any) for non-breached + positive return, apply participation/cap
            if not barrier_status.breached and worst_return > Decimal("0"):
                upside = worst_return * participation
                if cap is not None:
                    max_return = cap - Decimal("1")
                    if upside > max_return:
                        upside = max_return
                        cap_applied = True
                payout_amount = denom * (Decimal("1") + upside)

        elif pt == ProtectionType.none:
            # No protection: full participation up and down
            ret = worst_return * participation
            if cap is not None:
                max_return = cap - Decimal("1")
                if ret > max_return:
                    ret = max_return
                    cap_applied = True
            payout_amount = denom * (Decimal("1") + ret)

        # Handle digital override
        if payoff.digital_return is not None:
            if worst_return >= Decimal("0"):
                payout_amount = denom * (Decimal("1") + payoff.digital_return)
                protection_applied = False
                cap_applied = False
            # else: fall through to normal downside calculation (already done above)

        # Clamp to 0 (cannot lose more than principal for non-leveraged)
        if payout_amount < Decimal("0"):
            payout_amount = Decimal("0")

        return MaturitySettlement(
            date=product.final_valuation_date,
            underlier_final_levels=final_underlier_levels,
            underlier_returns=underlier_returns,
            barrier_breached=barrier_status.breached,
            protection_applied=protection_applied,
            cap_applied=cap_applied,
            payout_amount=payout_amount,
        )

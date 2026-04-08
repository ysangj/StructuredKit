from __future__ import annotations
from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Optional, TYPE_CHECKING
from .events import LifecycleEvent, IssuanceEvent, CouponObservation, AutocallResult, MaturitySettlement
from .coupon_engine import CouponEngine
from .autocall_engine import AutocallEngine
from .barrier import BarrierEngine
from .settlement import SettlementEngine
if TYPE_CHECKING:
    from structuredkit.models.product import StructuredProduct


class LifecycleEngine:
    """
    Full lifecycle replay engine for structured products.

    Processes all observation dates in chronological order,
    applying coupon observations, autocall evaluations, barrier
    checks, and final settlement.
    """

    @staticmethod
    def _normalize_market_data(market_data: Any) -> Dict[date, Dict[str, Decimal]]:
        """
        Normalize various market_data formats to Dict[date, Dict[str, Decimal]].

        Accepts:
        - dict of {date_string: {reference: price}}
        - dict of {date: {reference: price}}
        - list of (date, {reference: price}) tuples
        - pandas DataFrame with DatetimeIndex and column names = underlier references
        """
        if isinstance(market_data, dict):
            result = {}
            for k, v in market_data.items():
                if isinstance(k, str):
                    k = date.fromisoformat(k)
                result[k] = {ref: Decimal(str(price)) for ref, price in v.items()}
            return result
        elif isinstance(market_data, list):
            result = {}
            for item in market_data:
                d, levels = item
                if isinstance(d, str):
                    d = date.fromisoformat(d)
                result[d] = {ref: Decimal(str(price)) for ref, price in levels.items()}
            return result
        else:
            # Try pandas DataFrame
            try:
                result = {}
                for idx, row in market_data.iterrows():
                    if hasattr(idx, 'date'):
                        d = idx.date()
                    else:
                        d = idx
                    result[d] = {col: Decimal(str(row[col])) for col in market_data.columns}
                return result
            except Exception as e:
                raise ValueError(f"Unsupported market_data format: {type(market_data)}") from e

    @staticmethod
    def full_history(
        product: "StructuredProduct",
        market_data: Any,
    ) -> List[LifecycleEvent]:
        """
        Run the full lifecycle of a structured product.

        Args:
            product: The StructuredProduct to evaluate
            market_data: Price data in any supported format

        Returns:
            List of LifecycleEvent in chronological order
        """
        from structuredkit.models.enums import BarrierObservationType

        data = LifecycleEngine._normalize_market_data(market_data)
        events: List[LifecycleEvent] = []

        # Emit issuance event
        initial_levels = {comp.reference: comp.initial_level for comp in product.underlier.components}
        events.append(IssuanceEvent(
            date=product.issue_date,
            denomination=product.denomination,
            underlier_initial_levels=initial_levels,
        ))

        # Collect and sort all observation dates
        coupon_dates = set()
        autocall_dates = set()

        if product.coupon is not None:
            coupon_dates = set(product.coupon.observation_dates)
        if product.autocall is not None:
            autocall_dates = set(product.autocall.observation_dates)

        all_dates = sorted(coupon_dates | autocall_dates)

        # Initialize engines
        coupon_engine = CouponEngine()
        autocall_engine = AutocallEngine()

        autocalled = False

        for obs_date in all_dates:
            levels = data.get(obs_date)
            if levels is None:
                continue  # skip dates with no market data

            # Process coupon first, then autocall
            if obs_date in coupon_dates:
                coupon_obs = coupon_engine.observe(product, obs_date, levels)
                events.append(coupon_obs)

            if obs_date in autocall_dates:
                autocall_result = autocall_engine.evaluate(product, obs_date, levels)
                events.append(autocall_result)

                if autocall_result.triggered:
                    autocalled = True
                    break  # stop processing further dates

        if not autocalled:
            # Get final valuation date data
            final_levels = data.get(product.final_valuation_date)
            if final_levels is None:
                # Fall back to last available date
                available = sorted(data.keys())
                if available:
                    final_levels = data[available[-1]]
                else:
                    raise ValueError("No market data available for final valuation")

            # Run barrier check
            barrier_type = product.payoff.barrier_type
            if barrier_type == BarrierObservationType.american:
                barrier_status = BarrierEngine.check_american(product, data)
            else:
                # European (or no barrier)
                barrier_status = BarrierEngine.check_european(product, final_levels)

            # Calculate settlement
            settlement = SettlementEngine.calculate(product, final_levels, barrier_status)
            events.append(settlement)

        return events

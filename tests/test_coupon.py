"""Comprehensive tests for the CouponEngine."""

from datetime import date
from decimal import Decimal

import pytest

from structuredkit.models.enums import (
    CouponType,
    ProductType,
    ProtectionType,
    UnderlierType,
)
from structuredkit.models.underlier import Underlier, UnderlierComponent
from structuredkit.models.payoff import PayoffStructure
from structuredkit.models.coupon_schedule import CouponSchedule
from structuredkit.models.product import StructuredProduct
from structuredkit.engine.coupon_engine import CouponEngine

OBS_DATES = [date(2025, 5, 1), date(2025, 8, 1), date(2025, 11, 1), date(2026, 2, 1)]
PAY_DATES = [date(2025, 5, 3), date(2025, 8, 3), date(2025, 11, 3), date(2026, 2, 3)]


def make_product_with_coupon(
    coupon_type,
    annualized_rate,
    barrier=None,
    memory=False,
    denomination=Decimal("1000"),
):
    return StructuredProduct(
        issuer="Test",
        product_name="Test Note",
        product_type=ProductType.contingent_coupon_note,
        trade_date=date(2025, 1, 15),
        issue_date=date(2025, 2, 3),
        final_valuation_date=date(2026, 1, 29),
        maturity_date=date(2026, 2, 3),
        denomination=denomination,
        underlier=Underlier(
            type=UnderlierType.single,
            components=[
                UnderlierComponent(
                    reference="SPX",
                    asset_class="equity_index",
                    initial_level=Decimal("4800"),
                )
            ],
        ),
        payoff=PayoffStructure(
            protection_type=ProtectionType.buffer,
            protection_level=Decimal("0.80"),
        ),
        coupon=CouponSchedule(
            type=coupon_type,
            annualized_rate=Decimal(str(annualized_rate)),
            frequency="quarterly",
            barrier=Decimal(str(barrier)) if barrier is not None else None,
            memory=memory,
            observation_dates=OBS_DATES,
            payment_dates=PAY_DATES,
        ),
    )


# ---------------------------------------------------------------------------
# Fixed coupon tests
# ---------------------------------------------------------------------------

class TestFixedCoupon:
    def test_fixed_coupon_always_pays(self):
        """$1000 note, 10% annual, quarterly = $25.00 per quarter.
        Fixed coupon pays regardless of underlier level."""
        product = make_product_with_coupon(CouponType.fixed, "0.10")
        engine = CouponEngine()

        # SPX at 60% of initial — should still pay
        result = engine.observe(
            product,
            observation_date=OBS_DATES[0],
            underlier_levels={"SPX": Decimal("2880")},
        )

        assert result.coupon_amount == Decimal("25")
        assert result.barrier_met is True

    def test_fixed_coupon_pays_above_initial(self):
        """Fixed coupon also pays when underlier is up."""
        product = make_product_with_coupon(CouponType.fixed, "0.10")
        engine = CouponEngine()

        result = engine.observe(
            product,
            observation_date=OBS_DATES[0],
            underlier_levels={"SPX": Decimal("5760")},  # 120% of initial
        )

        assert result.coupon_amount == Decimal("25")
        assert result.barrier_met is True

    def test_fixed_coupon_per_period_math(self):
        """Verify per-period amount: 1000 * 0.10 / 4 = 25."""
        product = make_product_with_coupon(CouponType.fixed, "0.10", denomination=Decimal("1000"))
        engine = CouponEngine()
        result = engine.observe(product, OBS_DATES[0], {"SPX": Decimal("4800")})
        assert result.coupon_amount == Decimal("25")

    def test_fixed_coupon_large_denomination(self):
        """$100,000 note, 8% annual quarterly = $2,000 per quarter."""
        product = make_product_with_coupon(
            CouponType.fixed, "0.08", denomination=Decimal("100000")
        )
        engine = CouponEngine()
        result = engine.observe(product, OBS_DATES[0], {"SPX": Decimal("4800")})
        assert result.coupon_amount == Decimal("2000")


# ---------------------------------------------------------------------------
# Contingent coupon tests
# ---------------------------------------------------------------------------

class TestContingentCoupon:
    def test_contingent_coupon_barrier_met(self):
        """10% annual, quarterly, barrier=0.70.
        SPX at 75% of initial (3600/4800 = 0.75) → 0.75 >= 0.70 → pays $25."""
        product = make_product_with_coupon(CouponType.contingent, "0.10", barrier="0.70")
        engine = CouponEngine()

        result = engine.observe(
            product,
            observation_date=OBS_DATES[0],
            underlier_levels={"SPX": Decimal("3600")},
        )

        assert result.barrier_met is True
        assert result.coupon_amount == Decimal("25")
        assert result.underlier_performance["SPX"] == Decimal("3600") / Decimal("4800")

    def test_contingent_coupon_barrier_not_met(self):
        """10% annual, quarterly, barrier=0.70.
        SPX at 65% of initial (3120/4800 = 0.65) → 0.65 < 0.70 → coupon = $0."""
        product = make_product_with_coupon(CouponType.contingent, "0.10", barrier="0.70")
        engine = CouponEngine()

        result = engine.observe(
            product,
            observation_date=OBS_DATES[0],
            underlier_levels={"SPX": Decimal("3120")},
        )

        assert result.barrier_met is False
        assert result.coupon_amount == Decimal("0")

    def test_contingent_coupon_at_exact_barrier(self):
        """SPX exactly at barrier level → barrier met (>= comparison)."""
        product = make_product_with_coupon(CouponType.contingent, "0.10", barrier="0.70")
        engine = CouponEngine()

        # 70% of 4800 = 3360
        result = engine.observe(
            product,
            observation_date=OBS_DATES[0],
            underlier_levels={"SPX": Decimal("3360")},
        )

        assert result.barrier_met is True
        assert result.coupon_amount == Decimal("25")

    def test_contingent_coupon_no_barrier(self):
        """Contingent coupon with no barrier always pays."""
        product = make_product_with_coupon(CouponType.contingent, "0.10", barrier=None)
        engine = CouponEngine()

        result = engine.observe(
            product,
            observation_date=OBS_DATES[0],
            underlier_levels={"SPX": Decimal("1000")},  # very low
        )

        assert result.barrier_met is True
        assert result.coupon_amount == Decimal("25")

    def test_contingent_independent_observations(self):
        """Each observation is independent for contingent coupons (no memory)."""
        product = make_product_with_coupon(CouponType.contingent, "0.10", barrier="0.70")
        engine = CouponEngine()

        # Q1: miss
        r1 = engine.observe(product, OBS_DATES[0], {"SPX": Decimal("3120")})
        # Q2: miss again
        r2 = engine.observe(product, OBS_DATES[1], {"SPX": Decimal("3000")})
        # Q3: hit → pays ONLY current period (no memory)
        r3 = engine.observe(product, OBS_DATES[2], {"SPX": Decimal("4000")})

        assert r1.coupon_amount == Decimal("0")
        assert r2.coupon_amount == Decimal("0")
        assert r3.coupon_amount == Decimal("25")  # not $75


# ---------------------------------------------------------------------------
# Memory coupon tests
# ---------------------------------------------------------------------------

class TestMemoryCoupon:
    def test_memory_coupon_q1_miss_q2_hit(self):
        """Q1 miss, Q2 hit → Q2 pays both Q1 and Q2 ($50)."""
        product = make_product_with_coupon(
            CouponType.memory, "0.10", barrier="0.70", memory=True
        )
        engine = CouponEngine()

        # Q1: SPX at 60% → miss
        r1 = engine.observe(product, OBS_DATES[0], {"SPX": Decimal("2880")})
        assert r1.coupon_amount == Decimal("0")
        assert r1.accumulated_unpaid == Decimal("25")
        assert r1.barrier_met is False

        # Q2: SPX at 80% → hit → pays Q1 + Q2
        r2 = engine.observe(product, OBS_DATES[1], {"SPX": Decimal("3840")})
        assert r2.coupon_amount == Decimal("50")
        assert r2.accumulated_unpaid == Decimal("0")
        assert r2.barrier_met is True

    def test_memory_coupon_q1_q2_miss_q3_hit(self):
        """Q1 miss, Q2 miss, Q3 hit → Q3 pays $75 (three quarters)."""
        product = make_product_with_coupon(
            CouponType.memory, "0.10", barrier="0.70", memory=True
        )
        engine = CouponEngine()

        # Q1: miss
        r1 = engine.observe(product, OBS_DATES[0], {"SPX": Decimal("2880")})
        assert r1.coupon_amount == Decimal("0")
        assert r1.accumulated_unpaid == Decimal("25")

        # Q2: miss
        r2 = engine.observe(product, OBS_DATES[1], {"SPX": Decimal("3000")})
        assert r2.coupon_amount == Decimal("0")
        assert r2.accumulated_unpaid == Decimal("50")

        # Q3: hit
        r3 = engine.observe(product, OBS_DATES[2], {"SPX": Decimal("4000")})
        assert r3.coupon_amount == Decimal("75")
        assert r3.accumulated_unpaid == Decimal("0")

    def test_memory_coupon_all_hit(self):
        """All quarters met → each pays exactly $25."""
        product = make_product_with_coupon(
            CouponType.memory, "0.10", barrier="0.70", memory=True
        )
        engine = CouponEngine()

        for obs_date in OBS_DATES:
            result = engine.observe(product, obs_date, {"SPX": Decimal("4800")})
            assert result.coupon_amount == Decimal("25")
            assert result.accumulated_unpaid == Decimal("0")

    def test_memory_coupon_all_miss(self):
        """All quarters missed → each pays $0, accumulation grows."""
        product = make_product_with_coupon(
            CouponType.memory, "0.10", barrier="0.70", memory=True
        )
        engine = CouponEngine()

        for i, obs_date in enumerate(OBS_DATES, start=1):
            result = engine.observe(product, obs_date, {"SPX": Decimal("2000")})
            assert result.coupon_amount == Decimal("0")
            assert result.accumulated_unpaid == Decimal("25") * i

    def test_memory_coupon_hit_resets_accumulation(self):
        """After a payment, accumulator resets and subsequent misses start fresh."""
        product = make_product_with_coupon(
            CouponType.memory, "0.10", barrier="0.70", memory=True
        )
        engine = CouponEngine()

        # Q1: miss
        engine.observe(product, OBS_DATES[0], {"SPX": Decimal("2880")})
        # Q2: hit → pays $50, resets to 0
        r2 = engine.observe(product, OBS_DATES[1], {"SPX": Decimal("4000")})
        assert r2.coupon_amount == Decimal("50")
        assert r2.accumulated_unpaid == Decimal("0")

        # Q3: miss → only Q3 accumulates (not Q1+Q2+Q3)
        r3 = engine.observe(product, OBS_DATES[2], {"SPX": Decimal("2000")})
        assert r3.coupon_amount == Decimal("0")
        assert r3.accumulated_unpaid == Decimal("25")

        # Q4: hit → pays Q3 + Q4 only
        r4 = engine.observe(product, OBS_DATES[3], {"SPX": Decimal("4800")})
        assert r4.coupon_amount == Decimal("50")
        assert r4.accumulated_unpaid == Decimal("0")


# ---------------------------------------------------------------------------
# Worst-of underlier tests
# ---------------------------------------------------------------------------

class TestWorstOfCoupon:
    def _make_worst_of_product(self, barrier="0.70"):
        return StructuredProduct(
            issuer="Test",
            product_name="Worst-Of Test",
            product_type=ProductType.worst_of_barrier_note,
            trade_date=date(2025, 1, 15),
            issue_date=date(2025, 2, 3),
            final_valuation_date=date(2026, 1, 29),
            maturity_date=date(2026, 2, 3),
            denomination=Decimal("1000"),
            underlier=Underlier(
                type=UnderlierType.worst_of,
                components=[
                    UnderlierComponent(
                        reference="AAPL",
                        asset_class="single_stock",
                        initial_level=Decimal("185"),
                        weight=Decimal("0.5"),
                    ),
                    UnderlierComponent(
                        reference="MSFT",
                        asset_class="single_stock",
                        initial_level=Decimal("350"),
                        weight=Decimal("0.5"),
                    ),
                ],
            ),
            payoff=PayoffStructure(
                protection_type=ProtectionType.barrier,
                protection_level=Decimal("0.70"),
            ),
            coupon=CouponSchedule(
                type=CouponType.contingent,
                annualized_rate=Decimal("0.10"),
                frequency="quarterly",
                barrier=Decimal(barrier) if barrier else None,
                observation_dates=OBS_DATES,
                payment_dates=PAY_DATES,
            ),
        )

    def test_worst_of_coupon_worst_below_barrier(self):
        """AAPL at 90%, MSFT at 65% → worst (MSFT at 65%) < 70% barrier → NOT paid."""
        product = self._make_worst_of_product(barrier="0.70")
        engine = CouponEngine()

        # AAPL: 185 * 0.90 = 166.50
        # MSFT: 350 * 0.65 = 227.50
        result = engine.observe(
            product,
            observation_date=OBS_DATES[0],
            underlier_levels={
                "AAPL": Decimal("166.50"),
                "MSFT": Decimal("227.50"),
            },
        )

        assert result.barrier_met is False
        assert result.coupon_amount == Decimal("0")
        # Verify individual performances
        aapl_perf = Decimal("166.50") / Decimal("185")
        msft_perf = Decimal("227.50") / Decimal("350")
        assert result.underlier_performance["AAPL"] == aapl_perf
        assert result.underlier_performance["MSFT"] == msft_perf
        # Worst is MSFT
        assert msft_perf < Decimal("0.70")

    def test_worst_of_coupon_both_above_barrier(self):
        """Both components above barrier → worst is still above barrier → pays."""
        product = self._make_worst_of_product(barrier="0.70")
        engine = CouponEngine()

        # AAPL: 185 * 0.80 = 148.00
        # MSFT: 350 * 0.75 = 262.50
        result = engine.observe(
            product,
            observation_date=OBS_DATES[0],
            underlier_levels={
                "AAPL": Decimal("148.00"),
                "MSFT": Decimal("262.50"),
            },
        )

        assert result.barrier_met is True
        assert result.coupon_amount == Decimal("25")

    def test_worst_of_uses_minimum_not_average(self):
        """Even with one component at 200%, if the other is below barrier, no coupon."""
        product = self._make_worst_of_product(barrier="0.70")
        engine = CouponEngine()

        # AAPL at 200%, MSFT at 50%
        result = engine.observe(
            product,
            observation_date=OBS_DATES[0],
            underlier_levels={
                "AAPL": Decimal("370"),    # 200% of 185
                "MSFT": Decimal("175"),    # 50% of 350
            },
        )

        assert result.barrier_met is False
        assert result.coupon_amount == Decimal("0")


# ---------------------------------------------------------------------------
# Error handling tests
# ---------------------------------------------------------------------------

class TestCouponEngineErrors:
    def test_missing_market_data_raises(self):
        """Raises ValueError when underlier data is missing."""
        product = make_product_with_coupon(CouponType.contingent, "0.10", barrier="0.70")
        engine = CouponEngine()

        with pytest.raises(ValueError, match="Missing market data for underlier"):
            engine.observe(product, OBS_DATES[0], {})

    def test_no_coupon_schedule_raises(self):
        """Raises ValueError when product has no coupon schedule."""
        product = StructuredProduct(
            issuer="Test",
            product_name="No Coupon",
            product_type=ProductType.buffered_note,
            trade_date=date(2025, 1, 15),
            issue_date=date(2025, 2, 3),
            final_valuation_date=date(2026, 1, 29),
            maturity_date=date(2026, 2, 3),
            denomination=Decimal("1000"),
            underlier=Underlier(
                type=UnderlierType.single,
                components=[
                    UnderlierComponent(
                        reference="SPX",
                        asset_class="equity_index",
                        initial_level=Decimal("4800"),
                    )
                ],
            ),
            payoff=PayoffStructure(protection_type=ProtectionType.buffer, protection_level=Decimal("0.80")),
        )
        engine = CouponEngine()

        with pytest.raises(ValueError, match="Product has no coupon schedule"):
            engine.observe(product, OBS_DATES[0], {"SPX": Decimal("4800")})

    def test_engine_is_stateful_across_observations(self):
        """CouponEngine accumulates state correctly across multiple calls."""
        product = make_product_with_coupon(
            CouponType.memory, "0.10", barrier="0.70", memory=True
        )
        engine = CouponEngine()

        assert engine._accumulated_unpaid == Decimal("0")
        engine.observe(product, OBS_DATES[0], {"SPX": Decimal("2880")})
        assert engine._accumulated_unpaid == Decimal("25")
        engine.observe(product, OBS_DATES[1], {"SPX": Decimal("2880")})
        assert engine._accumulated_unpaid == Decimal("50")

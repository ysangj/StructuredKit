"""Comprehensive tests for the AutocallEngine."""

from datetime import date
from decimal import Decimal

import pytest

from structuredkit.models.enums import ProductType, ProtectionType, UnderlierType
from structuredkit.models.underlier import Underlier, UnderlierComponent
from structuredkit.models.payoff import PayoffStructure
from structuredkit.models.autocall_schedule import AutocallSchedule
from structuredkit.models.product import StructuredProduct
from structuredkit.engine.autocall_engine import AutocallEngine


def make_autocall_product(
    trigger_level="1.00",
    call_premium_type="accreting",
    call_premium="0.025",
    step_down=False,
    step_down_schedule=None,
    denomination=Decimal("1000"),
    first_observation=date(2025, 5, 1),
):
    obs_dates = [date(2025, 5, 1), date(2025, 8, 1), date(2025, 11, 1), date(2026, 2, 1)]
    return StructuredProduct(
        issuer="Test",
        product_name="Test Autocall",
        product_type=ProductType.autocallable_note,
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
            protection_level=Decimal("0.70"),
        ),
        autocall=AutocallSchedule(
            trigger_level=Decimal(trigger_level),
            observation_frequency="quarterly",
            observation_dates=obs_dates,
            call_premium_type=call_premium_type,
            call_premium=Decimal(call_premium) if call_premium else None,
            step_down=step_down,
            step_down_schedule=step_down_schedule,
            first_observation=first_observation,
        ),
    )


# ---------------------------------------------------------------------------
# Basic trigger tests
# ---------------------------------------------------------------------------

class TestAutocallTrigger:
    def test_simple_autocall_triggered(self):
        """SPX at 102% → triggers at 100% barrier.
        Accreting premium 2.5% * 1 period = 2.5% → redemption = $1025."""
        product = make_autocall_product(
            trigger_level="1.00",
            call_premium_type="accreting",
            call_premium="0.025",
        )
        engine = AutocallEngine()

        # 4800 * 1.02 = 4896
        result = engine.evaluate(
            product,
            observation_date=date(2025, 5, 1),
            underlier_levels={"SPX": Decimal("4896")},
        )

        assert result.triggered is True
        assert result.redemption_amount == Decimal("1025")

    def test_autocall_not_triggered(self):
        """SPX at 98% → below 100% trigger → NOT triggered."""
        product = make_autocall_product(trigger_level="1.00")
        engine = AutocallEngine()

        # 4800 * 0.98 = 4704
        result = engine.evaluate(
            product,
            observation_date=date(2025, 5, 1),
            underlier_levels={"SPX": Decimal("4704")},
        )

        assert result.triggered is False
        assert result.redemption_amount is None

    def test_autocall_at_exact_trigger(self):
        """SPX exactly at trigger level → triggered (>= comparison)."""
        product = make_autocall_product(trigger_level="1.00")
        engine = AutocallEngine()

        # 4800 * 1.00 = 4800
        result = engine.evaluate(
            product,
            observation_date=date(2025, 5, 1),
            underlier_levels={"SPX": Decimal("4800")},
        )

        assert result.triggered is True

    def test_autocall_just_below_trigger(self):
        """SPX just barely below trigger → NOT triggered."""
        product = make_autocall_product(trigger_level="1.00")
        engine = AutocallEngine()

        result = engine.evaluate(
            product,
            observation_date=date(2025, 5, 1),
            underlier_levels={"SPX": Decimal("4799.99")},
        )

        assert result.triggered is False
        assert result.redemption_amount is None


# ---------------------------------------------------------------------------
# Non-call period tests
# ---------------------------------------------------------------------------

class TestNonCallPeriod:
    def test_non_call_period_not_triggered(self):
        """Observe before first_observation → never triggered even if SPX is high."""
        # first_observation is 2025-08-01, but we observe on 2025-05-01
        product = make_autocall_product(
            first_observation=date(2025, 8, 1),
        )
        engine = AutocallEngine()

        # SPX at 200% — would normally trigger
        result = engine.evaluate(
            product,
            observation_date=date(2025, 5, 1),
            underlier_levels={"SPX": Decimal("9600")},
        )

        assert result.triggered is False
        assert result.redemption_amount is None

    def test_non_call_period_returns_empty_performance(self):
        """Before first_observation, underlier_performance is empty dict."""
        product = make_autocall_product(first_observation=date(2025, 8, 1))
        engine = AutocallEngine()

        result = engine.evaluate(
            product,
            observation_date=date(2025, 5, 1),
            underlier_levels={"SPX": Decimal("4800")},
        )

        assert result.underlier_performance == {}

    def test_first_observation_date_is_callable(self):
        """On exactly the first_observation date, the product CAN autocall."""
        product = make_autocall_product(first_observation=date(2025, 5, 1))
        engine = AutocallEngine()

        result = engine.evaluate(
            product,
            observation_date=date(2025, 5, 1),
            underlier_levels={"SPX": Decimal("4800")},  # at 100%
        )

        assert result.triggered is True


# ---------------------------------------------------------------------------
# Accreting premium tests
# ---------------------------------------------------------------------------

class TestAccretingPremium:
    def test_accreting_premium_q1(self):
        """Q1 trigger: 2.5% * 1 = 2.5% premium → redemption = $1025."""
        product = make_autocall_product(
            call_premium_type="accreting", call_premium="0.025"
        )
        engine = AutocallEngine()

        result = engine.evaluate(
            product,
            observation_date=date(2025, 5, 1),
            underlier_levels={"SPX": Decimal("4896")},
        )

        assert result.triggered is True
        assert result.redemption_amount == Decimal("1025")

    def test_accreting_premium_q3(self):
        """Q1 miss, Q2 miss, Q3 trigger: premium 2% * 3 = 6% → redemption = $1060."""
        product = make_autocall_product(
            trigger_level="1.00",
            call_premium_type="accreting",
            call_premium="0.02",
        )
        engine = AutocallEngine()

        # Q1: miss
        r1 = engine.evaluate(
            product,
            observation_date=date(2025, 5, 1),
            underlier_levels={"SPX": Decimal("4704")},  # 98%
        )
        assert r1.triggered is False

        # Q2: miss
        r2 = engine.evaluate(
            product,
            observation_date=date(2025, 8, 1),
            underlier_levels={"SPX": Decimal("4656")},  # 97%
        )
        assert r2.triggered is False

        # Q3: trigger (102%)
        r3 = engine.evaluate(
            product,
            observation_date=date(2025, 11, 1),
            underlier_levels={"SPX": Decimal("4896")},  # 102%
        )
        assert r3.triggered is True
        # periods_elapsed = 3, premium = 0.02 * 3 = 0.06
        assert r3.redemption_amount == Decimal("1060")

    def test_accreting_premium_increments_even_when_not_triggered(self):
        """periods_elapsed increments even on non-triggered observations."""
        product = make_autocall_product(
            call_premium_type="accreting", call_premium="0.025"
        )
        engine = AutocallEngine()

        assert engine._periods_elapsed == 0
        # Q1: miss
        engine.evaluate(product, date(2025, 5, 1), {"SPX": Decimal("4000")})
        assert engine._periods_elapsed == 1
        # Q2: miss
        engine.evaluate(product, date(2025, 8, 1), {"SPX": Decimal("4000")})
        assert engine._periods_elapsed == 2


# ---------------------------------------------------------------------------
# Fixed premium tests
# ---------------------------------------------------------------------------

class TestFixedPremium:
    def test_fixed_premium_q1(self):
        """Fixed 5% premium at Q1 trigger → redemption = $1050."""
        product = make_autocall_product(
            call_premium_type="fixed",
            call_premium="0.05",
        )
        engine = AutocallEngine()

        result = engine.evaluate(
            product,
            observation_date=date(2025, 5, 1),
            underlier_levels={"SPX": Decimal("4896")},
        )

        assert result.triggered is True
        assert result.redemption_amount == Decimal("1050")

    def test_fixed_premium_q3_same_as_q1(self):
        """Fixed premium doesn't change regardless of when triggered."""
        product = make_autocall_product(
            call_premium_type="fixed",
            call_premium="0.05",
        )
        engine = AutocallEngine()

        # Q1: miss
        engine.evaluate(product, date(2025, 5, 1), {"SPX": Decimal("4000")})
        # Q2: miss
        engine.evaluate(product, date(2025, 8, 1), {"SPX": Decimal("4000")})
        # Q3: trigger
        r3 = engine.evaluate(product, date(2025, 11, 1), {"SPX": Decimal("4896")})

        assert r3.triggered is True
        assert r3.redemption_amount == Decimal("1050")  # same fixed premium

    def test_no_premium_redemption_at_par(self):
        """No call premium → redemption = par ($1000)."""
        product = make_autocall_product(
            call_premium_type="none",
            call_premium=None,
        )
        engine = AutocallEngine()

        result = engine.evaluate(
            product,
            observation_date=date(2025, 5, 1),
            underlier_levels={"SPX": Decimal("4896")},
        )

        assert result.triggered is True
        assert result.redemption_amount == Decimal("1000")


# ---------------------------------------------------------------------------
# Step-down trigger tests
# ---------------------------------------------------------------------------

class TestStepDownAutocall:
    STEP_DOWN_SCHEDULE = [
        (date(2025, 5, 1), Decimal("1.00")),
        (date(2025, 8, 1), Decimal("1.00")),
        (date(2025, 11, 1), Decimal("1.00")),
        (date(2026, 2, 1), Decimal("0.95")),
        (date(2026, 5, 1), Decimal("0.95")),
        (date(2026, 8, 1), Decimal("0.90")),
    ]

    def test_step_down_year2_triggered(self):
        """On date(2026,2,1) trigger is 0.95. SPX at 97% → 0.97 >= 0.95 → triggered."""
        product = make_autocall_product(
            trigger_level="1.00",
            call_premium_type="accreting",
            call_premium="0.025",
            step_down=True,
            step_down_schedule=self.STEP_DOWN_SCHEDULE,
        )
        engine = AutocallEngine()

        # Q1-Q3: miss (below 100%)
        for obs_date in [date(2025, 5, 1), date(2025, 8, 1), date(2025, 11, 1)]:
            engine.evaluate(product, obs_date, {"SPX": Decimal("4656")})  # 97%

        # Q4: observe on 2026-02-01, trigger steps down to 0.95
        r4 = engine.evaluate(
            product,
            observation_date=date(2026, 2, 1),
            underlier_levels={"SPX": Decimal("4656")},  # 4800 * 0.97 = 4656
        )

        assert r4.triggered is True
        assert r4.trigger_level == Decimal("0.95")

    def test_step_down_year1_not_triggered_at_97pct(self):
        """In year 1, trigger=1.00. SPX at 97% → NOT triggered."""
        product = make_autocall_product(
            trigger_level="1.00",
            step_down=True,
            step_down_schedule=self.STEP_DOWN_SCHEDULE,
        )
        engine = AutocallEngine()

        result = engine.evaluate(
            product,
            observation_date=date(2025, 5, 1),
            underlier_levels={"SPX": Decimal("4656")},  # 97%
        )

        assert result.triggered is False
        assert result.trigger_level == Decimal("1.00")

    def test_step_down_no_schedule_uses_base_trigger(self):
        """step_down=True but no schedule → falls back to base trigger_level."""
        product = make_autocall_product(
            trigger_level="1.00",
            step_down=True,
            step_down_schedule=None,  # no schedule provided
        )
        engine = AutocallEngine()

        result = engine.evaluate(
            product,
            observation_date=date(2025, 5, 1),
            underlier_levels={"SPX": Decimal("4896")},  # 102%
        )

        assert result.triggered is True
        assert result.trigger_level == Decimal("1.00")


# ---------------------------------------------------------------------------
# Worst-of underlier tests
# ---------------------------------------------------------------------------

class TestWorstOfAutocall:
    def _make_worst_of_autocall(self):
        obs_dates = [date(2025, 5, 1), date(2025, 8, 1), date(2025, 11, 1), date(2026, 2, 1)]
        return StructuredProduct(
            issuer="Test",
            product_name="Worst-Of Autocall",
            product_type=ProductType.autocallable_note,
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
                protection_type=ProtectionType.buffer,
                protection_level=Decimal("0.70"),
            ),
            autocall=AutocallSchedule(
                trigger_level=Decimal("1.00"),
                observation_frequency="quarterly",
                observation_dates=obs_dates,
                call_premium_type="accreting",
                call_premium=Decimal("0.025"),
                first_observation=date(2025, 5, 1),
            ),
        )

    def test_worst_of_autocall_not_triggered(self):
        """AAPL at 104%, MSFT at 99% → worst (MSFT at 99%) < 100% trigger → NOT triggered."""
        product = self._make_worst_of_autocall()
        engine = AutocallEngine()

        # AAPL: 185 * 1.04 = 192.40
        # MSFT: 350 * 0.99 = 346.50
        result = engine.evaluate(
            product,
            observation_date=date(2025, 5, 1),
            underlier_levels={
                "AAPL": Decimal("192.40"),
                "MSFT": Decimal("346.50"),
            },
        )

        assert result.triggered is False
        assert result.redemption_amount is None
        # Worst performer is MSFT at 99%
        msft_perf = Decimal("346.50") / Decimal("350")
        assert result.underlier_performance["MSFT"] == msft_perf
        assert msft_perf < Decimal("1.00")

    def test_worst_of_autocall_triggered_both_above(self):
        """Both AAPL and MSFT above trigger → triggered."""
        product = self._make_worst_of_autocall()
        engine = AutocallEngine()

        # AAPL: 185 * 1.05 = 194.25
        # MSFT: 350 * 1.03 = 360.50
        result = engine.evaluate(
            product,
            observation_date=date(2025, 5, 1),
            underlier_levels={
                "AAPL": Decimal("194.25"),
                "MSFT": Decimal("360.50"),
            },
        )

        assert result.triggered is True
        assert result.redemption_amount == Decimal("1025")

    def test_worst_of_uses_minimum_performance(self):
        """With one component very high, worst-of still uses the minimum."""
        product = self._make_worst_of_autocall()
        engine = AutocallEngine()

        # AAPL at 200%, MSFT at 98% → worst is MSFT, not triggered
        result = engine.evaluate(
            product,
            observation_date=date(2025, 5, 1),
            underlier_levels={
                "AAPL": Decimal("370"),   # 200% of 185
                "MSFT": Decimal("343"),   # 98% of 350
            },
        )

        assert result.triggered is False


# ---------------------------------------------------------------------------
# Result fields tests
# ---------------------------------------------------------------------------

class TestAutocallResultFields:
    def test_result_contains_correct_performance(self):
        """AutocallResult includes correct underlier_performance values."""
        product = make_autocall_product()
        engine = AutocallEngine()

        result = engine.evaluate(
            product,
            observation_date=date(2025, 5, 1),
            underlier_levels={"SPX": Decimal("4896")},
        )

        expected_perf = Decimal("4896") / Decimal("4800")
        assert result.underlier_performance["SPX"] == expected_perf

    def test_result_contains_observation_date(self):
        """AutocallResult.observation_date matches the passed observation_date."""
        product = make_autocall_product()
        engine = AutocallEngine()

        obs_date = date(2025, 8, 1)
        # First call to advance past Q1
        engine.evaluate(product, date(2025, 5, 1), {"SPX": Decimal("4000")})
        result = engine.evaluate(product, obs_date, {"SPX": Decimal("4896")})

        assert result.observation_date == obs_date
        assert result.date == obs_date

    def test_result_contains_trigger_level(self):
        """AutocallResult.trigger_level matches the schedule trigger."""
        product = make_autocall_product(trigger_level="1.00")
        engine = AutocallEngine()

        result = engine.evaluate(
            product,
            observation_date=date(2025, 5, 1),
            underlier_levels={"SPX": Decimal("4000")},
        )

        assert result.trigger_level == Decimal("1.00")


# ---------------------------------------------------------------------------
# Error handling tests
# ---------------------------------------------------------------------------

class TestAutocallEngineErrors:
    def test_missing_market_data_raises(self):
        """Raises ValueError when underlier data is missing."""
        product = make_autocall_product()
        engine = AutocallEngine()

        with pytest.raises(ValueError, match="Missing market data for underlier"):
            engine.evaluate(
                product,
                observation_date=date(2025, 5, 1),
                underlier_levels={},
            )

    def test_no_autocall_schedule_raises(self):
        """Raises ValueError when product has no autocall schedule."""
        product = StructuredProduct(
            issuer="Test",
            product_name="No Autocall",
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
            payoff=PayoffStructure(
                protection_type=ProtectionType.buffer,
                protection_level=Decimal("0.80"),
            ),
        )
        engine = AutocallEngine()

        with pytest.raises(ValueError, match="Product has no autocall schedule"):
            engine.evaluate(
                product,
                observation_date=date(2025, 5, 1),
                underlier_levels={"SPX": Decimal("4800")},
            )

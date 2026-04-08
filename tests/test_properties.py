"""Property-based tests using Hypothesis for StructuredKit."""

from hypothesis import given, settings, assume
from hypothesis import strategies as st
from decimal import Decimal
from datetime import date

from structuredkit.models.enums import ProductType, UnderlierType, ProtectionType, CouponType
from structuredkit.models.underlier import Underlier, UnderlierComponent
from structuredkit.models.payoff import PayoffStructure
from structuredkit.models.coupon_schedule import CouponSchedule
from structuredkit.models.product import StructuredProduct
from structuredkit.engine.settlement import SettlementEngine
from structuredkit.engine.barrier import BarrierStatus


# ---------------------------------------------------------------------------
# Helper: build minimal products
# ---------------------------------------------------------------------------

def make_buffered_product(protection_level):
    return StructuredProduct(
        issuer="Test",
        product_name="Test",
        product_type=ProductType.buffered_note,
        trade_date=date(2025, 1, 1),
        issue_date=date(2025, 2, 1),
        final_valuation_date=date(2027, 1, 29),
        maturity_date=date(2027, 2, 1),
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
            protection_level=protection_level,
        ),
    )


def make_contingent_product(barrier, protection_level):
    obs = [date(2025, 5, 1), date(2025, 8, 1)]
    return StructuredProduct(
        issuer="Test",
        product_name="Test",
        product_type=ProductType.contingent_coupon_note,
        trade_date=date(2025, 1, 1),
        issue_date=date(2025, 2, 1),
        final_valuation_date=date(2027, 1, 29),
        maturity_date=date(2027, 2, 1),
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
            protection_level=protection_level,
        ),
        coupon=CouponSchedule(
            type=CouponType.contingent,
            annualized_rate=Decimal("0.10"),
            frequency="quarterly",
            barrier=barrier,
            observation_dates=obs,
            payment_dates=obs,
        ),
    )


def make_settlement_product(protection_level):
    return StructuredProduct(
        issuer="Test",
        product_name="Test",
        product_type=ProductType.buffered_note,
        trade_date=date(2025, 1, 1),
        issue_date=date(2025, 2, 1),
        final_valuation_date=date(2027, 1, 29),
        maturity_date=date(2027, 2, 1),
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
            protection_level=protection_level,
        ),
    )


def make_barrier_product(protection_level):
    from structuredkit.models.enums import BarrierObservationType

    return StructuredProduct(
        issuer="Test",
        product_name="Test",
        product_type=ProductType.worst_of_barrier_note,
        trade_date=date(2025, 1, 1),
        issue_date=date(2025, 2, 1),
        final_valuation_date=date(2027, 1, 29),
        maturity_date=date(2027, 2, 1),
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
            protection_type=ProtectionType.barrier,
            protection_level=protection_level,
            barrier_type=BarrierObservationType.european,
        ),
    )


def make_autocall_product(trigger_level):
    from structuredkit.models.autocall_schedule import AutocallSchedule

    obs = [date(2025, 5, 1)]
    return StructuredProduct(
        issuer="Test",
        product_name="Test",
        product_type=ProductType.autocallable_note,
        trade_date=date(2025, 1, 1),
        issue_date=date(2025, 2, 1),
        final_valuation_date=date(2027, 1, 29),
        maturity_date=date(2027, 2, 1),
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
            protection_level=Decimal("0.70"),
        ),
        autocall=AutocallSchedule(
            trigger_level=trigger_level,
            observation_frequency="quarterly",
            observation_dates=obs,
            call_premium_type="none",
            first_observation=date(2025, 5, 1),
        ),
    )


# ---------------------------------------------------------------------------
# Property 1: Any protection_level in [0.01, 0.99] for a buffered note passes validation
# ---------------------------------------------------------------------------

@given(st.decimals(min_value="0.01", max_value="0.99", places=2, allow_nan=False, allow_infinity=False))
@settings(max_examples=50)
def test_any_valid_protection_level_passes(protection_level):
    """Any protection_level in [0.01, 0.99] should produce a valid buffered note."""
    product = make_buffered_product(protection_level=protection_level)
    result = product.validate_product()
    assert result.valid, (
        f"protection_level={protection_level} should be valid but got: {result.summary()}"
    )


# ---------------------------------------------------------------------------
# Property 2: Any coupon barrier in [0.01, 0.99] should pass validation
# ---------------------------------------------------------------------------

@given(st.decimals(min_value="0.01", max_value="0.99", places=2, allow_nan=False, allow_infinity=False))
@settings(max_examples=50)
def test_any_valid_coupon_barrier_passes(barrier):
    """Any coupon barrier in [0.01, 0.99] should produce a valid contingent coupon note."""
    # Use a fixed low protection_level to avoid warnings that affect valid=True
    protection_level = Decimal("0.50")
    product = make_contingent_product(barrier=barrier, protection_level=protection_level)
    result = product.validate_product()
    assert result.valid, f"barrier={barrier} should be valid: {result.summary()}"


# ---------------------------------------------------------------------------
# Property 3: Buffered note with exactly 0% underlier return → denomination returned
# ---------------------------------------------------------------------------

@given(st.decimals(min_value="0.01", max_value="0.49", places=2, allow_nan=False, allow_infinity=False))
@settings(max_examples=30)
def test_zero_return_buffered_note_returns_denomination(buffer_size):
    """A buffered note with 0% underlier return should pay back exactly the denomination."""
    protection_level = Decimal("1") - buffer_size
    product = make_settlement_product(protection_level=protection_level)
    # SPX stays at initial level → 0% return
    final_levels = {"SPX": Decimal("4800")}
    settlement = SettlementEngine.calculate(
        product, final_levels, BarrierStatus(breached=False)
    )
    assert settlement.payout_amount == Decimal("1000"), (
        f"Expected 1000, got {settlement.payout_amount}"
    )


# ---------------------------------------------------------------------------
# Property 4: Underlier at EXACTLY the barrier → NOT breached
# ---------------------------------------------------------------------------

@given(st.decimals(min_value="0.50", max_value="0.90", places=2, allow_nan=False, allow_infinity=False))
@settings(max_examples=30)
def test_underlier_at_exact_barrier_not_breached(barrier_level):
    """When the underlier lands exactly at the barrier level, the barrier is NOT breached."""
    from structuredkit.engine.barrier import BarrierEngine

    initial = Decimal("4800")
    exact_level = initial * barrier_level
    product = make_barrier_product(protection_level=barrier_level)
    status = BarrierEngine.check_european(product, {"SPX": exact_level})
    assert not status.breached, (
        f"At barrier {barrier_level}, should NOT be breached (at-or-above rule)"
    )


# ---------------------------------------------------------------------------
# Property 5: Underlier at exactly autocall trigger → triggered
# ---------------------------------------------------------------------------

@given(st.decimals(min_value="0.80", max_value="1.20", places=2, allow_nan=False, allow_infinity=False))
@settings(max_examples=30)
def test_underlier_at_exact_trigger_fires_autocall(trigger_level):
    """When the underlier lands exactly at the autocall trigger level, it should trigger."""
    from structuredkit.engine.autocall_engine import AutocallEngine

    initial = Decimal("4800")
    exact_level = initial * trigger_level
    product = make_autocall_product(trigger_level=trigger_level)
    engine = AutocallEngine()
    result = engine.evaluate(product, date(2025, 5, 1), {"SPX": exact_level})
    assert result.triggered, (
        f"At exactly trigger {trigger_level}, should be triggered"
    )

"""Edge case tests for StructuredKit engines."""

from datetime import date
from decimal import Decimal

from structuredkit.models.enums import (
    ProductType,
    UnderlierType,
    ProtectionType,
    CouponType,
    BarrierObservationType,
)
from structuredkit.models.underlier import Underlier, UnderlierComponent
from structuredkit.models.payoff import PayoffStructure
from structuredkit.models.coupon_schedule import CouponSchedule
from structuredkit.models.product import StructuredProduct
from structuredkit.engine.barrier import BarrierStatus, BarrierEngine
from structuredkit.engine.settlement import SettlementEngine
from structuredkit.engine.autocall_engine import AutocallEngine
from structuredkit.engine.coupon_engine import CouponEngine


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _make_product(
    product_type=ProductType.buffered_note,
    protection_type=ProtectionType.buffer,
    protection_level=Decimal("0.80"),
    barrier_type=None,
    components=None,
    underlier_type=UnderlierType.single,
    coupon=None,
    autocall=None,
    denomination=Decimal("1000"),
):
    if components is None:
        components = [
            UnderlierComponent(
                reference="SPX",
                asset_class="equity_index",
                initial_level=Decimal("4800"),
            )
        ]
    return StructuredProduct(
        issuer="Test",
        product_name="Test",
        product_type=product_type,
        trade_date=date(2025, 1, 1),
        issue_date=date(2025, 2, 1),
        final_valuation_date=date(2027, 1, 29),
        maturity_date=date(2027, 2, 1),
        denomination=denomination,
        underlier=Underlier(type=underlier_type, components=components),
        payoff=PayoffStructure(
            protection_type=protection_type,
            protection_level=protection_level,
            barrier_type=barrier_type,
        ),
        coupon=coupon,
        autocall=autocall,
    )


# ---------------------------------------------------------------------------
# Edge case 1: Single observation date
# ---------------------------------------------------------------------------

def test_single_observation_date():
    """Product with a single observation date works correctly and does not crash."""
    obs = [date(2025, 5, 1)]
    coupon = CouponSchedule(
        type=CouponType.contingent,
        annualized_rate=Decimal("0.08"),
        frequency="quarterly",
        barrier=Decimal("0.70"),
        observation_dates=obs,
        payment_dates=obs,
    )
    product = _make_product(
        product_type=ProductType.contingent_coupon_note,
        coupon=coupon,
    )
    engine = CouponEngine()
    # SPX above barrier → coupon paid
    result = engine.observe(product, obs[0], {"SPX": Decimal("4800")})
    assert result.barrier_met is True
    assert result.coupon_amount > Decimal("0")

    # Validate product
    validation = product.validate_product()
    assert validation.valid, validation.summary()


# ---------------------------------------------------------------------------
# Edge case 2: Worst-of basket where both underliers have identical returns
# ---------------------------------------------------------------------------

def test_worst_of_identical_returns():
    """Worst-of basket where both underliers have identical -10% returns → -10% used."""
    components = [
        UnderlierComponent(
            reference="AAPL",
            asset_class="single_stock",
            initial_level=Decimal("1000"),
            weight=Decimal("0.50"),
        ),
        UnderlierComponent(
            reference="MSFT",
            asset_class="single_stock",
            initial_level=Decimal("1000"),
            weight=Decimal("0.50"),
        ),
    ]
    product = _make_product(
        product_type=ProductType.worst_of_barrier_note,
        protection_type=ProtectionType.buffer,
        protection_level=Decimal("0.80"),  # 20% buffer
        underlier_type=UnderlierType.worst_of,
        components=components,
    )
    # Both stocks at -10% — within 20% buffer → should return full denomination
    final_levels = {"AAPL": Decimal("900"), "MSFT": Decimal("900")}
    result = SettlementEngine.calculate(product, final_levels, BarrierStatus(breached=False))
    assert result.payout_amount == Decimal("1000")
    assert result.protection_applied is True


# ---------------------------------------------------------------------------
# Edge case 3: Zero coupon rate always pays $0
# ---------------------------------------------------------------------------

def test_zero_coupon_rate():
    """Contingent coupon with annualized_rate=0 always pays $0, even if barrier is met."""
    obs = [date(2025, 5, 1)]
    coupon = CouponSchedule(
        type=CouponType.contingent,
        annualized_rate=Decimal("0"),
        frequency="quarterly",
        barrier=Decimal("0.70"),
        observation_dates=obs,
        payment_dates=obs,
    )
    product = _make_product(
        product_type=ProductType.contingent_coupon_note,
        coupon=coupon,
    )
    engine = CouponEngine()
    # SPX well above barrier
    result = engine.observe(product, obs[0], {"SPX": Decimal("4800")})
    assert result.barrier_met is True
    assert result.coupon_amount == Decimal("0")


# ---------------------------------------------------------------------------
# Edge case 4: Buffer of exactly 0% (protection_level=1.0, no buffer at all)
# ---------------------------------------------------------------------------

def test_buffer_exactly_zero():
    """Buffer of 0% (protection_level=1.0): any negative return flows through immediately."""
    product = _make_product(
        protection_type=ProtectionType.buffer,
        protection_level=Decimal("1.0"),  # buffer_size = 1 - 1.0 = 0.0
    )
    # SPX at -5% (4560) → beyond_buffer = -0.05 + 0.0 = -0.05
    # payout = 1000 * (1 + (-0.05)) = 950
    final_levels = {"SPX": Decimal("4560")}
    result = SettlementEngine.calculate(product, final_levels, BarrierStatus(breached=False))
    assert result.payout_amount == Decimal("950")
    assert result.protection_applied is True


# ---------------------------------------------------------------------------
# Edge case 5: Autocall triggered on the very first observation date
# ---------------------------------------------------------------------------

def test_autocall_triggered_first_observation():
    """Autocall triggered on the very first observation date returns principal (no premium)."""
    from structuredkit.models.autocall_schedule import AutocallSchedule

    obs = [date(2025, 5, 1), date(2025, 8, 1), date(2025, 11, 1)]
    autocall = AutocallSchedule(
        trigger_level=Decimal("1.00"),
        observation_frequency="quarterly",
        observation_dates=obs,
        call_premium_type="none",
        first_observation=date(2025, 5, 1),
    )
    product = _make_product(
        product_type=ProductType.autocallable_note,
        autocall=autocall,
    )
    engine = AutocallEngine()
    # SPX exactly at 100% → triggers
    result = engine.evaluate(product, obs[0], {"SPX": Decimal("4800")})
    assert result.triggered is True
    # No call premium → redemption = denomination * (1 + 0) = 1000
    assert result.redemption_amount == Decimal("1000")


# ---------------------------------------------------------------------------
# Edge case 6: Worst-of basket with three identical returns
# ---------------------------------------------------------------------------

def test_worst_of_basket_all_identical():
    """Worst-of three underliers with identical returns produces correct settlement."""
    components = [
        UnderlierComponent(
            reference="AAPL",
            asset_class="single_stock",
            initial_level=Decimal("1000"),
            weight=Decimal("0.333"),
        ),
        UnderlierComponent(
            reference="MSFT",
            asset_class="single_stock",
            initial_level=Decimal("1000"),
            weight=Decimal("0.333"),
        ),
        UnderlierComponent(
            reference="GOOGL",
            asset_class="single_stock",
            initial_level=Decimal("1000"),
            weight=Decimal("0.334"),
        ),
    ]
    product = _make_product(
        product_type=ProductType.worst_of_barrier_note,
        protection_type=ProtectionType.barrier,
        protection_level=Decimal("0.60"),
        barrier_type=BarrierObservationType.european,
        underlier_type=UnderlierType.worst_of,
        components=components,
    )
    # All three at -30% → worst perf = 0.70, barrier = 0.60 → NOT breached
    final_levels = {
        "AAPL": Decimal("700"),
        "MSFT": Decimal("700"),
        "GOOGL": Decimal("700"),
    }
    status = BarrierEngine.check_european(product, final_levels)
    assert not status.breached, "At 70% (above 60% barrier), barrier should not be breached"
    result = SettlementEngine.calculate(product, final_levels, status)
    assert result.payout_amount == Decimal("1000"), (
        f"Expected $1000 (barrier not breached), got {result.payout_amount}"
    )

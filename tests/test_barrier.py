from datetime import date
from decimal import Decimal
from structuredkit.models.enums import ProductType, UnderlierType, ProtectionType, BarrierObservationType
from structuredkit.models.underlier import Underlier, UnderlierComponent
from structuredkit.models.payoff import PayoffStructure
from structuredkit.models.product import StructuredProduct
from structuredkit.engine.barrier import BarrierEngine


def make_barrier_product(barrier_level="0.60", barrier_type_str="european"):
    bt = BarrierObservationType.european if barrier_type_str == "european" else BarrierObservationType.american
    return StructuredProduct(
        issuer="Test",
        product_name="Test Barrier Note",
        product_type=ProductType.worst_of_barrier_note,
        trade_date=date(2025, 1, 15),
        issue_date=date(2025, 2, 3),
        final_valuation_date=date(2026, 1, 29),
        maturity_date=date(2026, 2, 3),
        denomination=Decimal("1000"),
        underlier=Underlier(
            type=UnderlierType.single,
            components=[UnderlierComponent(reference="SPX", asset_class="equity_index", initial_level=Decimal("4800"))]
        ),
        payoff=PayoffStructure(
            protection_type=ProtectionType.barrier,
            protection_level=Decimal(barrier_level),
            barrier_type=bt,
        ),
    )


def test_european_not_breached():
    """Final at 75% (3600), barrier=0.60. 0.75 >= 0.60 → NOT breached."""
    product = make_barrier_product(barrier_level="0.60", barrier_type_str="european")
    final_levels = {"SPX": Decimal("3600")}
    status = BarrierEngine.check_european(product, final_levels)
    assert status.breached is False
    assert status.breach_date is None
    assert status.underlier_level_at_breach is None


def test_european_breached():
    """Final at 55% (2640), barrier=0.60. 0.55 < 0.60 → breached."""
    product = make_barrier_product(barrier_level="0.60", barrier_type_str="european")
    final_levels = {"SPX": Decimal("2640")}
    status = BarrierEngine.check_european(product, final_levels)
    assert status.breached is True
    assert status.breach_date == date(2026, 1, 29)
    assert status.underlier_level_at_breach == Decimal("2640")


def test_american_breached_mid_series():
    """
    Timeseries where day 45 level = 2784 (58%), but maturity = 110% (5280).
    Barrier=0.60. Breached on day 45 (2025-03-18).
    """
    product = make_barrier_product(barrier_level="0.60", barrier_type_str="american")
    timeseries = {
        date(2025, 3, 18): {"SPX": Decimal("2784")},
        date(2026, 1, 29): {"SPX": Decimal("5280")},
    }
    status = BarrierEngine.check_american(product, timeseries)
    assert status.breached is True
    assert status.breach_date == date(2025, 3, 18)
    assert status.underlier_level_at_breach == Decimal("2784")


def test_american_never_breached():
    """Timeseries always above 65%. Barrier=0.60. NOT breached."""
    product = make_barrier_product(barrier_level="0.60", barrier_type_str="american")
    timeseries = {
        date(2025, 6, 1): {"SPX": Decimal("3120")},   # 65% of 4800
        date(2026, 1, 29): {"SPX": Decimal("5280")},  # 110% of 4800
    }
    status = BarrierEngine.check_american(product, timeseries)
    assert status.breached is False
    assert status.breach_date is None


def test_at_exact_barrier_not_breached():
    """Final exactly at barrier (2880 = 60% of 4800, barrier=0.60). NOT breached (at_or_above)."""
    product = make_barrier_product(barrier_level="0.60", barrier_type_str="european")
    final_levels = {"SPX": Decimal("2880")}
    status = BarrierEngine.check_european(product, final_levels)
    assert status.breached is False

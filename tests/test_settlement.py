from datetime import date
from decimal import Decimal
from structuredkit.models.enums import ProductType, UnderlierType, ProtectionType, BarrierObservationType
from structuredkit.models.underlier import Underlier, UnderlierComponent
from structuredkit.models.payoff import PayoffStructure
from structuredkit.models.product import StructuredProduct
from structuredkit.engine.barrier import BarrierStatus
from structuredkit.engine.settlement import SettlementEngine


def make_settlement_product(protection_type, protection_level=None, participation="1.0",
                            cap_level=None, downside_leverage="1.0", digital_return=None,
                            barrier_type=None, denomination="1000"):
    bt = None
    if barrier_type:
        bt = BarrierObservationType.european if barrier_type == "european" else BarrierObservationType.american
    return StructuredProduct(
        issuer="Test",
        product_name="Test Settlement",
        product_type=ProductType.buffered_note,
        trade_date=date(2025, 1, 15),
        issue_date=date(2025, 2, 3),
        final_valuation_date=date(2027, 1, 29),
        maturity_date=date(2027, 2, 3),
        denomination=Decimal(denomination),
        underlier=Underlier(type=UnderlierType.single, components=[
            UnderlierComponent(reference="SPX", asset_class="equity_index", initial_level=Decimal("4800"))
        ]),
        payoff=PayoffStructure(
            protection_type=protection_type,
            protection_level=Decimal(str(protection_level)) if protection_level else None,
            participation_rate=Decimal(participation),
            cap_level=Decimal(str(cap_level)) if cap_level else None,
            downside_leverage=Decimal(downside_leverage),
            digital_return=Decimal(str(digital_return)) if digital_return else None,
            barrier_type=bt,
        ),
    )


# ---- Buffered note tests (protection_type=buffer, protection_level=0.80 → buffer=0.20) ----

def test_buffered_within_buffer():
    """SPX at -10% (final=4320). abs(-0.10) <= 0.20 → payout = $1000."""
    product = make_settlement_product(ProtectionType.buffer, protection_level="0.80")
    final_levels = {"SPX": Decimal("4320")}
    barrier_status = BarrierStatus(breached=False)
    result = SettlementEngine.calculate(product, final_levels, barrier_status)
    assert result.payout_amount == Decimal("1000")
    assert result.protection_applied is True
    assert result.barrier_breached is False


def test_buffered_beyond_buffer():
    """
    SPX at -30% (final=3360). return=-0.30, buffer=0.20, beyond=-0.10.
    payout = 1000 * (1 + (-0.30+0.20)) = 1000 * 0.90 = $900
    """
    product = make_settlement_product(ProtectionType.buffer, protection_level="0.80")
    final_levels = {"SPX": Decimal("3360")}
    barrier_status = BarrierStatus(breached=False)
    result = SettlementEngine.calculate(product, final_levels, barrier_status)
    assert result.payout_amount == Decimal("900")
    assert result.protection_applied is True


def test_buffered_positive_no_cap():
    """SPX at +15% (final=5520). payout = 1000 * 1.15 = $1150."""
    product = make_settlement_product(ProtectionType.buffer, protection_level="0.80")
    final_levels = {"SPX": Decimal("5520")}
    barrier_status = BarrierStatus(breached=False)
    result = SettlementEngine.calculate(product, final_levels, barrier_status)
    assert result.payout_amount == Decimal("1150")
    assert result.cap_applied is False


def test_buffered_positive_with_cap():
    """
    SPX at +25% (final=6000), cap_level=1.20. upside=0.25, cap=0.20 → cap_applied.
    payout = 1000 * 1.20 = $1200
    """
    product = make_settlement_product(ProtectionType.buffer, protection_level="0.80", cap_level="1.20")
    final_levels = {"SPX": Decimal("6000")}
    barrier_status = BarrierStatus(breached=False)
    result = SettlementEngine.calculate(product, final_levels, barrier_status)
    assert result.payout_amount == Decimal("1200")
    assert result.cap_applied is True


# ---- Principal protected tests (protection_type=full) ----

def test_principal_protected_negative():
    """SPX at -40% (final=2880). max(0, -0.40*1.0)=0 → payout = $1000 (floor)."""
    product = make_settlement_product(ProtectionType.full)
    final_levels = {"SPX": Decimal("2880")}
    barrier_status = BarrierStatus(breached=False)
    result = SettlementEngine.calculate(product, final_levels, barrier_status)
    assert result.payout_amount == Decimal("1000")
    assert result.protection_applied is True


def test_principal_protected_positive_with_participation_and_cap():
    """
    protection_type=full, participation=1.50, cap_level=1.40.
    SPX at +30% (final=6240). upside=0.30*1.50=0.45, cap=0.40 → capped.
    payout = 1000 * 1.40 = $1400
    """
    product = make_settlement_product(ProtectionType.full, participation="1.50", cap_level="1.40")
    final_levels = {"SPX": Decimal("6240")}
    barrier_status = BarrierStatus(breached=False)
    result = SettlementEngine.calculate(product, final_levels, barrier_status)
    assert result.payout_amount == Decimal("1400")
    assert result.cap_applied is True


# ---- Barrier (European) tests (protection_type=barrier, protection_level=0.60) ----

def test_barrier_european_not_breached():
    """Final at 65% (3120), barrier=0.60. NOT breached → payout = $1000."""
    product = make_settlement_product(
        ProtectionType.barrier, protection_level="0.60", barrier_type="european"
    )
    final_levels = {"SPX": Decimal("3120")}
    barrier_status = BarrierStatus(breached=False)
    result = SettlementEngine.calculate(product, final_levels, barrier_status)
    assert result.payout_amount == Decimal("1000")
    assert result.barrier_breached is False
    assert result.protection_applied is True


def test_barrier_european_breached():
    """
    Final at 55% (2640), barrier=0.60. Breached.
    underlier_return = 2640/4800 - 1 = -0.45. payout = 1000 * (1 + (-0.45)) = $550
    """
    product = make_settlement_product(
        ProtectionType.barrier, protection_level="0.60", barrier_type="european"
    )
    final_levels = {"SPX": Decimal("2640")}
    barrier_status = BarrierStatus(breached=True, breach_date=date(2027, 1, 29),
                                   underlier_level_at_breach=Decimal("2640"))
    result = SettlementEngine.calculate(product, final_levels, barrier_status)
    assert result.payout_amount == Decimal("550")
    assert result.barrier_breached is True


# ---- Worst-of tests ----

def test_worst_of_settlement():
    """
    AAPL at +10% (1100), MSFT at -25% (750), buffer=20%.
    worst = MSFT = -25%. abs(-0.25)=0.25 > buffer=0.20.
    beyond = -0.25 + 0.20 = -0.05. payout = 1000 * (1 + (-0.05)) = $950.
    """
    product = StructuredProduct(
        issuer="Test",
        product_name="Test Worst-Of Settlement",
        product_type=ProductType.worst_of_barrier_note,
        trade_date=date(2025, 1, 15),
        issue_date=date(2025, 2, 3),
        final_valuation_date=date(2027, 1, 29),
        maturity_date=date(2027, 2, 3),
        denomination=Decimal("1000"),
        underlier=Underlier(
            type=UnderlierType.worst_of,
            components=[
                UnderlierComponent(reference="AAPL", asset_class="single_stock",
                                   initial_level=Decimal("1000"), weight=Decimal("0.50")),
                UnderlierComponent(reference="MSFT", asset_class="single_stock",
                                   initial_level=Decimal("1000"), weight=Decimal("0.50")),
            ]
        ),
        payoff=PayoffStructure(
            protection_type=ProtectionType.buffer,
            protection_level=Decimal("0.80"),  # buffer = 1 - 0.80 = 0.20
            participation_rate=Decimal("1.0"),
            downside_leverage=Decimal("1.0"),
        ),
    )
    final_levels = {"AAPL": Decimal("1100"), "MSFT": Decimal("750")}
    barrier_status = BarrierStatus(breached=False)
    result = SettlementEngine.calculate(product, final_levels, barrier_status)
    assert result.payout_amount == Decimal("950")
    assert result.protection_applied is True

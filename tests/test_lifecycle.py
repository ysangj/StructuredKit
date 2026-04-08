from datetime import date
from decimal import Decimal
from structuredkit.models.enums import ProductType, UnderlierType, ProtectionType, CouponType
from structuredkit.models.underlier import Underlier, UnderlierComponent
from structuredkit.models.payoff import PayoffStructure
from structuredkit.models.coupon_schedule import CouponSchedule
from structuredkit.models.autocall_schedule import AutocallSchedule
from structuredkit.models.product import StructuredProduct
from structuredkit.engine.lifecycle import LifecycleEngine
from structuredkit.engine.events import CouponObservation, AutocallResult, MaturitySettlement, IssuanceEvent


OBSERVATION_DATES = [
    date(2025, 5, 1),
    date(2025, 8, 1),
    date(2025, 11, 1),
    date(2026, 2, 1),
]


def make_autocall_product():
    """Create a product with quarterly coupon + quarterly autocall."""
    return StructuredProduct(
        issuer="Test",
        product_name="Test Autocallable Note",
        product_type=ProductType.autocallable_note,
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
            protection_level=Decimal("0.70"),  # 30% buffer
        ),
        coupon=CouponSchedule(
            type=CouponType.contingent,
            annualized_rate=Decimal("0.10"),  # 10% p.a.
            frequency="quarterly",
            barrier=Decimal("0.70"),
            observation_dates=OBSERVATION_DATES,
            payment_dates=OBSERVATION_DATES,
        ),
        autocall=AutocallSchedule(
            trigger_level=Decimal("1.00"),
            observation_frequency="quarterly",
            observation_dates=OBSERVATION_DATES,
            call_premium_type="accreting",
            call_premium=Decimal("0.025"),  # 2.5% per quarter
            first_observation=OBSERVATION_DATES[0],
        ),
    )


def test_lifecycle_autocall_in_q3():
    """
    Q1 (2025-05-01): SPX=4320 (90%) → coupon paid (90% > 70%), no autocall (90% < 100%)
    Q2 (2025-08-01): SPX=4560 (95%) → coupon paid, no autocall (95% < 100%)
    Q3 (2025-11-01): SPX=4896 (102%) → coupon paid, AUTOCALL TRIGGERED
    Q4 should NOT be processed.
    """
    product = make_autocall_product()
    market_data = {
        date(2025, 5, 1): {"SPX": Decimal("4320")},   # Q1: 90%
        date(2025, 8, 1): {"SPX": Decimal("4560")},   # Q2: 95%
        date(2025, 11, 1): {"SPX": Decimal("4896")},  # Q3: 102% → autocall
        date(2026, 2, 1): {"SPX": Decimal("4800")},   # Q4: should NOT be processed
        date(2026, 1, 29): {"SPX": Decimal("4800")},  # final val date: should NOT be processed
    }

    events = LifecycleEngine.full_history(product, market_data)

    # 1. events[0] is IssuanceEvent
    assert isinstance(events[0], IssuanceEvent), f"Expected IssuanceEvent, got {type(events[0])}"

    # 2. events[1] is CouponObservation for Q1
    assert isinstance(events[1], CouponObservation), f"Expected CouponObservation, got {type(events[1])}"
    assert events[1].date == date(2025, 5, 1)
    assert events[1].coupon_amount > 0
    assert events[1].barrier_met is True  # 90% > 70%

    # 3. events[2] is AutocallResult for Q1, triggered=False
    assert isinstance(events[2], AutocallResult), f"Expected AutocallResult, got {type(events[2])}"
    assert events[2].date == date(2025, 5, 1)
    assert events[2].triggered is False

    # 4. events[3] is CouponObservation for Q2
    assert isinstance(events[3], CouponObservation)
    assert events[3].date == date(2025, 8, 1)
    assert events[3].coupon_amount > 0

    # 5. events[4] is AutocallResult for Q2, triggered=False
    assert isinstance(events[4], AutocallResult)
    assert events[4].date == date(2025, 8, 1)
    assert events[4].triggered is False

    # 6. events[5] is CouponObservation for Q3
    assert isinstance(events[5], CouponObservation)
    assert events[5].date == date(2025, 11, 1)
    assert events[5].coupon_amount > 0

    # 7. events[6] is AutocallResult for Q3, triggered=True
    assert isinstance(events[6], AutocallResult)
    assert events[6].date == date(2025, 11, 1)
    assert events[6].triggered is True

    # 8. Total events = 7 (no Q4, no settlement)
    assert len(events) == 7, f"Expected 7 events, got {len(events)}: {[type(e).__name__ for e in events]}"

    # 9. Redemption amount for Q3 autocall: periods=3, premium=0.025*3=0.075, redemption=1000*1.075=$1075
    autocall_q3 = events[6]
    assert autocall_q3.redemption_amount == Decimal("1075"), \
        f"Expected $1075, got {autocall_q3.redemption_amount}"

    # 10. No MaturitySettlement in events
    assert not any(isinstance(e, MaturitySettlement) for e in events)


def test_lifecycle_no_autocall_reaches_maturity():
    """
    Underlier never reaches autocall trigger. Product runs to maturity.
    Final SPX at 90% (4320) — within 30% buffer → payout = $1000.
    """
    product = make_autocall_product()
    market_data = {
        date(2025, 5, 1): {"SPX": Decimal("4320")},
        date(2025, 8, 1): {"SPX": Decimal("4560")},
        date(2025, 11, 1): {"SPX": Decimal("4224")},
        date(2026, 2, 1): {"SPX": Decimal("4320")},
        date(2026, 1, 29): {"SPX": Decimal("4320")},  # final val at 90%
    }

    events = LifecycleEngine.full_history(product, market_data)

    # Last event is MaturitySettlement
    assert isinstance(events[-1], MaturitySettlement), \
        f"Expected MaturitySettlement, got {type(events[-1])}"

    settlement = events[-1]

    # barrier_breached=False (this is a buffer product, no barrier)
    assert settlement.barrier_breached is False

    # payout_amount = 1000 (90% loss of -10% is within 30% buffer)
    assert settlement.payout_amount == Decimal("1000"), \
        f"Expected $1000, got {settlement.payout_amount}"

"""Comprehensive tests for the StructuredKit validation engine.

Tests cover consistency checks (date ordering, level ranges, basket weights)
and completeness checks (required fields per product type).
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from structuredkit import StructuredProduct
from structuredkit.models.autocall_schedule import AutocallSchedule
from structuredkit.models.coupon_schedule import CouponSchedule
from structuredkit.models.enums import (
    BarrierObservationType,
    CouponType,
    ProductType,
    ProtectionType,
    SettlementType,
    UnderlierType,
)
from structuredkit.models.payoff import PayoffStructure
from structuredkit.models.underlier import Underlier, UnderlierComponent
from structuredkit.validation import Severity, ValidationResult


# ---------------------------------------------------------------------------
# Helpers / factories
# ---------------------------------------------------------------------------

def make_spx_underlier() -> Underlier:
    """Single SPX underlier component."""
    return Underlier(
        type=UnderlierType.single,
        components=[
            UnderlierComponent(
                reference="SPX",
                asset_class="equity_index",
                initial_level=Decimal("4800"),
            )
        ],
    )


def make_buffered_payoff(protection_level: str = "0.80") -> PayoffStructure:
    """Buffer payoff with a default 20% buffer."""
    return PayoffStructure(
        protection_type=ProtectionType.buffer,
        protection_level=Decimal(protection_level),
    )


def make_quarterly_coupon(
    issue_date: date,
    final_valuation_date: date,
    barrier: Decimal | None = Decimal("0.70"),
    memory: bool = False,
    coupon_type: CouponType = CouponType.contingent,
) -> CouponSchedule:
    """Four quarterly observation/payment dates within the product life."""
    # Space dates evenly within the product life (roughly quarterly)
    from datetime import timedelta

    duration = (final_valuation_date - issue_date).days
    quarter = duration // 4
    obs_dates = [
        issue_date + timedelta(days=quarter * i)
        for i in range(1, 5)
    ]
    # Clamp last date to final_valuation_date
    obs_dates[-1] = min(obs_dates[-1], final_valuation_date)
    pay_dates = [d + timedelta(days=2) for d in obs_dates]

    return CouponSchedule(
        type=coupon_type,
        annualized_rate=Decimal("0.08"),
        frequency="quarterly",
        barrier=barrier,
        memory=memory,
        observation_dates=obs_dates,
        payment_dates=pay_dates,
    )


def make_autocall_schedule(
    issue_date: date,
    final_valuation_date: date,
    first_observation_offset_days: int = 180,
    step_down: bool = False,
) -> AutocallSchedule:
    """Autocall schedule with quarterly observations after the non-call period."""
    from datetime import timedelta

    first_obs = issue_date + timedelta(days=first_observation_offset_days)
    duration = (final_valuation_date - first_obs).days
    quarter = max(duration // 4, 1)
    obs_dates = [
        first_obs + timedelta(days=quarter * i)
        for i in range(5)
    ]
    obs_dates = [d for d in obs_dates if d <= final_valuation_date]

    return AutocallSchedule(
        trigger_level=Decimal("1.00"),
        observation_frequency="quarterly",
        observation_dates=obs_dates,
        call_premium_type="fixed",
        call_premium=Decimal("0.02"),
        step_down=step_down,
        first_observation=first_obs,
    )


def make_valid_product(**overrides) -> StructuredProduct:
    """Create a minimal valid buffered note. Pass keyword overrides to customise fields."""
    issue_date = date(2025, 2, 3)
    final_valuation_date = date(2027, 1, 29)

    defaults = dict(
        issuer="Goldman Sachs",
        product_name="Test Buffered Note",
        product_type=ProductType.buffered_note,
        trade_date=date(2025, 1, 15),
        issue_date=issue_date,
        final_valuation_date=final_valuation_date,
        maturity_date=date(2027, 2, 3),
        denomination=Decimal("1000"),
        underlier=make_spx_underlier(),
        payoff=make_buffered_payoff(),
    )
    defaults.update(overrides)
    return StructuredProduct(**defaults)


# ---------------------------------------------------------------------------
# Test 1 — a well-formed product passes validation
# ---------------------------------------------------------------------------

def test_valid_product_passes():
    """A correctly constructed buffered note should have no errors."""
    product = make_valid_product()
    result = product.validate_product()
    assert result.valid is True
    assert result.errors == []


# ---------------------------------------------------------------------------
# Test 2 — maturity_date before issue_date
# ---------------------------------------------------------------------------

def test_maturity_before_issue_fails():
    """Setting maturity_date < issue_date must produce an ERROR."""
    product = make_valid_product(
        maturity_date=date(2024, 12, 31),  # before issue_date 2025-02-03
    )
    result = product.validate_product()
    assert result.valid is False
    field_paths = [e.field_path for e in result.errors]
    assert "maturity_date" in field_paths


# ---------------------------------------------------------------------------
# Test 3 — final_valuation_date after maturity_date
# ---------------------------------------------------------------------------

def test_final_valuation_after_maturity_fails():
    """final_valuation_date > maturity_date must produce an ERROR."""
    product = make_valid_product(
        final_valuation_date=date(2028, 1, 1),  # after maturity_date 2027-02-03
    )
    result = product.validate_product()
    assert result.valid is False
    field_paths = [e.field_path for e in result.errors]
    assert "final_valuation_date" in field_paths


# ---------------------------------------------------------------------------
# Test 4 — protection_level > 1 (entered as percentage) gives helpful error
# ---------------------------------------------------------------------------

def test_protection_level_too_high_error():
    """protection_level = 15 (entered as %) must give an ERROR with a 'did you mean' hint.

    Pydantic's field validator rejects values > 1, so we use model_construct
    throughout to inject the out-of-range value and test the consistency check directly.
    """
    bad_payoff = PayoffStructure.model_construct(
        protection_type=ProtectionType.buffer,
        protection_level=Decimal("15"),
        downside_leverage=Decimal("1.0"),
        participation_rate=Decimal("1.0"),
        worst_of=False,
        settlement_type=SettlementType.cash,
    )
    # Use model_construct on the product itself to bypass Pydantic re-validation.
    # We build from individual field values rather than model_dump() to avoid
    # serialised dicts being passed where model instances are expected.
    base = make_valid_product()
    product = StructuredProduct.model_construct(
        product_id=base.product_id,
        issuer=base.issuer,
        product_name=base.product_name,
        product_type=base.product_type,
        trade_date=base.trade_date,
        issue_date=base.issue_date,
        final_valuation_date=base.final_valuation_date,
        maturity_date=base.maturity_date,
        denomination=base.denomination,
        underlier=base.underlier,
        payoff=bad_payoff,
        coupon=base.coupon,
        autocall=base.autocall,
        currency=base.currency,
        issue_price=base.issue_price,
        offering_type=base.offering_type,
    )
    result = product.validate_product()

    assert result.valid is False
    error_messages = [e.message for e in result.errors]
    assert any("did you mean" in msg and "0.15" in msg for msg in error_messages), (
        f"Expected 'did you mean 0.15' hint in errors, got: {error_messages}"
    )


# ---------------------------------------------------------------------------
# Test 5 — protection_level = 0.97 triggers a WARNING
# ---------------------------------------------------------------------------

def test_protection_level_above_0_95_warning():
    """protection_level > 0.95 should produce a WARNING suggesting protection_type=full."""
    # Pydantic accepts 0.97 (it is between 0 and 1)
    payoff = PayoffStructure(
        protection_type=ProtectionType.buffer,
        protection_level=Decimal("0.97"),
    )
    product = make_valid_product(payoff=payoff)
    result = product.validate_product()

    # No errors expected for this specific check
    warning_paths = [w.field_path for w in result.warnings]
    assert "payoff.protection_level" in warning_paths


# ---------------------------------------------------------------------------
# Test 6 — coupon.barrier > 1 gives a helpful error
# ---------------------------------------------------------------------------

def test_coupon_barrier_too_high_error():
    """coupon.barrier = 70 (entered as %) must give an ERROR with a 'did you mean' hint."""
    issue_date = date(2025, 2, 3)
    final_val = date(2027, 1, 29)

    # Build a valid coupon, then inject bad barrier bypassing Pydantic field validation
    good_coupon = make_quarterly_coupon(issue_date, final_val)
    bad_coupon = CouponSchedule.model_construct(
        type=good_coupon.type,
        annualized_rate=good_coupon.annualized_rate,
        frequency=good_coupon.frequency,
        day_count=good_coupon.day_count,
        barrier=Decimal("70"),  # clearly a percentage entered by mistake
        memory=good_coupon.memory,
        observation_dates=good_coupon.observation_dates,
        payment_dates=good_coupon.payment_dates,
        payment_delay_days=good_coupon.payment_delay_days,
    )
    base = make_valid_product()
    product = StructuredProduct.model_construct(
        product_id=base.product_id,
        issuer=base.issuer,
        product_name=base.product_name,
        product_type=base.product_type,
        trade_date=base.trade_date,
        issue_date=base.issue_date,
        final_valuation_date=base.final_valuation_date,
        maturity_date=base.maturity_date,
        denomination=base.denomination,
        underlier=base.underlier,
        payoff=base.payoff,
        coupon=bad_coupon,
        autocall=base.autocall,
        currency=base.currency,
        issue_price=base.issue_price,
        offering_type=base.offering_type,
    )
    result = product.validate_product()

    assert result.valid is False
    error_messages = [e.message for e in result.errors]
    assert any("did you mean" in msg for msg in error_messages), (
        f"Expected 'did you mean' hint in errors, got: {error_messages}"
    )


# ---------------------------------------------------------------------------
# Test 7 — coupon.barrier below protection_level → WARNING
# ---------------------------------------------------------------------------

def test_coupon_barrier_below_protection_warning():
    """coupon.barrier (0.60) < protection_level (0.70) must produce a WARNING."""
    issue_date = date(2025, 2, 3)
    final_val = date(2027, 1, 29)

    coupon = make_quarterly_coupon(issue_date, final_val, barrier=Decimal("0.60"))
    payoff = PayoffStructure(
        protection_type=ProtectionType.buffer,
        protection_level=Decimal("0.70"),
    )
    product = make_valid_product(coupon=coupon, payoff=payoff)
    result = product.validate_product()

    warning_paths = [w.field_path for w in result.warnings]
    assert "coupon.barrier" in warning_paths, (
        f"Expected coupon.barrier warning, got warnings: {result.warnings}"
    )


# ---------------------------------------------------------------------------
# Test 8 — autocallable_note without autocall schedule → ERROR
# ---------------------------------------------------------------------------

def test_autocallable_without_autocall_fails():
    """autocallable_note with no autocall schedule must produce an ERROR."""
    product = make_valid_product(
        product_type=ProductType.autocallable_note,
        # No autocall kwarg — defaults to None
        autocall=None,
    )
    result = product.validate_product()
    assert result.valid is False
    field_paths = [e.field_path for e in result.errors]
    assert "autocall" in field_paths


# ---------------------------------------------------------------------------
# Test 9 — worst_of_barrier_note with a single underlier → ERROR
# ---------------------------------------------------------------------------

def test_worst_of_single_underlier_fails():
    """worst_of_barrier_note with only 1 underlier component must produce an ERROR."""
    payoff = PayoffStructure(
        protection_type=ProtectionType.barrier,
        barrier_type=BarrierObservationType.european,
        protection_level=Decimal("0.70"),
    )
    product = make_valid_product(
        product_type=ProductType.worst_of_barrier_note,
        payoff=payoff,
        underlier=make_spx_underlier(),  # single component
    )
    result = product.validate_product()
    assert result.valid is False
    field_paths = [e.field_path for e in result.errors]
    assert "underlier.components" in field_paths


# ---------------------------------------------------------------------------
# Test 10 — principal_protected_note with protection_type=buffer → ERROR
# ---------------------------------------------------------------------------

def test_principal_protected_not_full_fails():
    """principal_protected_note must have protection_type=full."""
    payoff = PayoffStructure(
        protection_type=ProtectionType.buffer,  # wrong
        protection_level=Decimal("0.80"),
    )
    product = make_valid_product(
        product_type=ProductType.principal_protected_note,
        payoff=payoff,
    )
    result = product.validate_product()
    assert result.valid is False
    field_paths = [e.field_path for e in result.errors]
    assert "payoff.protection_type" in field_paths


# ---------------------------------------------------------------------------
# Test 11 — autocall.first_observation only 30 days after issue → WARNING
# ---------------------------------------------------------------------------

def test_short_noncall_period_warning():
    """first_observation only 30 days after issue_date must produce a WARNING."""
    issue_date = date(2025, 2, 3)
    final_val = date(2027, 1, 29)

    autocall = make_autocall_schedule(
        issue_date,
        final_val,
        first_observation_offset_days=30,  # well under 90 days
    )
    product = make_valid_product(
        product_type=ProductType.autocallable_note,
        autocall=autocall,
        coupon=make_quarterly_coupon(issue_date, final_val),
    )
    result = product.validate_product()

    warning_paths = [w.field_path for w in result.warnings]
    assert "autocall.first_observation" in warning_paths, (
        f"Expected autocall.first_observation warning, got: {result.warnings}"
    )


# ---------------------------------------------------------------------------
# Test 12 — cap_level = 1.02 → WARNING (severely limits upside)
# ---------------------------------------------------------------------------

def test_cap_level_low_warning():
    """cap_level = 1.02 is below the 1.05 threshold and must produce a WARNING."""
    payoff = PayoffStructure(
        protection_type=ProtectionType.buffer,
        protection_level=Decimal("0.80"),
        cap_level=Decimal("1.02"),
    )
    product = make_valid_product(payoff=payoff)
    result = product.validate_product()

    warning_paths = [w.field_path for w in result.warnings]
    assert "payoff.cap_level" in warning_paths, (
        f"Expected payoff.cap_level warning, got: {result.warnings}"
    )

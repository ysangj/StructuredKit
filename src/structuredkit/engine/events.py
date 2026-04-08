from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Dict, List, Optional


@dataclass
class LifecycleEvent:
    """Base class for all lifecycle events."""
    date: date
    event_type: str = field(default="", init=False)


@dataclass
class IssuanceEvent(LifecycleEvent):
    """Emitted when the product is issued."""
    denomination: Decimal = field(default=Decimal("0"))
    underlier_initial_levels: Dict[str, Decimal] = field(default_factory=dict)
    event_type: str = field(default="issuance", init=False)

    def __post_init__(self):
        self.event_type = "issuance"


@dataclass
class CouponObservation(LifecycleEvent):
    """Result of a coupon observation date."""
    observation_date: date = field(default_factory=date.today)
    underlier_levels: Dict[str, Decimal] = field(default_factory=dict)
    underlier_performance: Dict[str, Decimal] = field(default_factory=dict)
    barrier_level: Optional[Decimal] = None
    barrier_met: bool = True
    coupon_amount: Decimal = Decimal("0")
    accumulated_unpaid: Decimal = Decimal("0")
    event_type: str = field(default="coupon_observation", init=False)

    def __post_init__(self):
        self.event_type = "coupon_observation"


@dataclass
class AutocallResult(LifecycleEvent):
    """Result of an autocall observation date."""
    observation_date: date = field(default_factory=date.today)
    underlier_levels: Dict[str, Decimal] = field(default_factory=dict)
    underlier_performance: Dict[str, Decimal] = field(default_factory=dict)
    trigger_level: Decimal = Decimal("1")
    triggered: bool = False
    redemption_amount: Optional[Decimal] = None
    event_type: str = field(default="autocall_result", init=False)

    def __post_init__(self):
        self.event_type = "autocall_result"


@dataclass
class BarrierBreachEvent(LifecycleEvent):
    """Emitted when an American barrier is breached."""
    breach_date: date = field(default_factory=date.today)
    underlier_level: Decimal = Decimal("0")
    barrier_level: Decimal = Decimal("0")
    event_type: str = field(default="barrier_breach", init=False)

    def __post_init__(self):
        self.event_type = "barrier_breach"


@dataclass
class MaturitySettlement(LifecycleEvent):
    """Final settlement at maturity."""
    underlier_final_levels: Dict[str, Decimal] = field(default_factory=dict)
    underlier_returns: Dict[str, Decimal] = field(default_factory=dict)
    barrier_breached: bool = False
    protection_applied: bool = False
    cap_applied: bool = False
    payout_amount: Decimal = Decimal("0")
    event_type: str = field(default="maturity_settlement", init=False)

    def __post_init__(self):
        self.event_type = "maturity_settlement"

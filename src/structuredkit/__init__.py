"""StructuredKit — Structured financial product schema, validation, and lifecycle engine.

Public API exports for the structuredkit package.
"""

from __future__ import annotations

VERSION = "0.1.0"

from .models import (
    AutocallSchedule,
    BarrierObservationType,
    CouponSchedule,
    CouponType,
    ObservationType,
    PayoffStructure,
    ProductType,
    ProtectionType,
    SettlementType,
    StructuredProduct,
    Underlier,
    UnderlierComponent,
    UnderlierType,
)
from .engine import LifecycleEngine

__all__ = [
    "VERSION",
    "StructuredProduct",
    "Underlier",
    "UnderlierComponent",
    "PayoffStructure",
    "CouponSchedule",
    "AutocallSchedule",
    "ProductType",
    "UnderlierType",
    "ProtectionType",
    "CouponType",
    "SettlementType",
    "BarrierObservationType",
    "ObservationType",
    "LifecycleEngine",
]

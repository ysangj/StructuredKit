"""Payoff structure models for structured products."""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, field_validator

from .enums import BarrierObservationType, ObservationType, ProtectionType, SettlementType


class PayoffStructure(BaseModel):
    """Describes the payoff mechanics of a structured product.

    Args:
        protection_type: How principal is protected on the downside.
        protection_level: Level expressed as decimal (e.g. 0.80 = 80% of initial).
            For a buffer, this is the floor below which losses begin.
            Must be between 0 and 1.
        barrier_type: Whether barrier is observed at European (maturity only)
            or American (continuous/daily) frequency.
        barrier_observation: Closing or intraday observation for barrier checks.
        downside_leverage: Multiplier applied to losses below the buffer/barrier.
            1.0 means 1-for-1 losses. Must be > 0.
        participation_rate: How much of the upside the investor captures. Must be > 0.
        cap_level: Maximum return level expressed as a decimal (e.g. 1.20 = 120% cap).
            Must be > 1.0 if provided.
        digital_return: Fixed return paid if underlier is at or above the barrier
            at observation, for digital note structures.
        worst_of: Whether payoff is based on the worst-performing underlier.
        settlement_type: Cash or physical settlement at maturity/autocall.

    Example:
        >>> payoff = PayoffStructure(
        ...     protection_type=ProtectionType.buffer,
        ...     protection_level=Decimal("0.80"),
        ...     participation_rate=Decimal("1.0"),
        ...     cap_level=Decimal("1.25"),
        ... )
    """

    protection_type: ProtectionType
    protection_level: Optional[Decimal] = None
    barrier_type: Optional[BarrierObservationType] = None
    barrier_observation: Optional[ObservationType] = None
    downside_leverage: Decimal = Decimal("1.0")
    participation_rate: Decimal = Decimal("1.0")
    cap_level: Optional[Decimal] = None
    digital_return: Optional[Decimal] = None
    worst_of: bool = False
    settlement_type: SettlementType = SettlementType.cash

    @field_validator("protection_level")
    @classmethod
    def validate_protection_level(cls, v: Optional[Decimal]) -> Optional[Decimal]:
        """Protection level must be between 0 and 1 (inclusive)."""
        if v is not None and not (Decimal("0") <= v <= Decimal("1")):
            raise ValueError(
                f"protection_level must be between 0 and 1, got {v}"
            )
        return v

    @field_validator("cap_level")
    @classmethod
    def validate_cap_level(cls, v: Optional[Decimal]) -> Optional[Decimal]:
        """Cap level must be greater than 1.0 if provided."""
        if v is not None and v <= Decimal("1.0"):
            raise ValueError(
                f"cap_level must be greater than 1.0 (e.g. 1.20 for a 120% cap), got {v}"
            )
        return v

    @field_validator("participation_rate")
    @classmethod
    def validate_participation_rate(cls, v: Decimal) -> Decimal:
        """Participation rate must be positive."""
        if v <= Decimal("0"):
            raise ValueError(
                f"participation_rate must be greater than 0, got {v}"
            )
        return v

    @field_validator("downside_leverage")
    @classmethod
    def validate_downside_leverage(cls, v: Decimal) -> Decimal:
        """Downside leverage must be positive."""
        if v <= Decimal("0"):
            raise ValueError(
                f"downside_leverage must be greater than 0, got {v}"
            )
        return v

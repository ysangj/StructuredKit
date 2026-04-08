"""ValidationResult and related types for structured product validation."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import List


class Severity(Enum):
    """Severity level of a validation finding."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass
class ValidationItem:
    """A single validation finding.

    Args:
        severity: How serious this finding is.
        message: Human-readable description of the finding.
        field_path: Dot-notation path to the field that triggered this finding.
    """

    severity: Severity
    message: str
    field_path: str = ""


@dataclass
class ValidationResult:
    """The outcome of running validation checks on a StructuredProduct.

    Args:
        valid: True if no errors were found.
        errors: List of ERROR-severity findings.
        warnings: List of WARNING-severity findings.
        info: List of INFO-severity findings.

    Example:
        >>> result = product.validate_product()
        >>> if not result.valid:
        ...     print(result.summary())
    """

    valid: bool
    errors: List[ValidationItem] = field(default_factory=list)
    warnings: List[ValidationItem] = field(default_factory=list)
    info: List[ValidationItem] = field(default_factory=list)

    def summary(self) -> str:
        """Return a human-readable summary of all validation findings.

        Returns:
            Multi-line string with validity status and all findings grouped by severity,
            with field paths included for traceability.

        Example:
            >>> result = product.validate_product()
            >>> print(result.summary())
            Validation failed
              ERROR [maturity_date]: maturity_date must be after issue_date
        """
        lines = [f"Validation {'passed' if self.valid else 'failed'}"]
        for e in self.errors:
            lines.append(f"  ERROR [{e.field_path}]: {e.message}")
        for w in self.warnings:
            lines.append(f"  WARNING [{w.field_path}]: {w.message}")
        for i in self.info:
            lines.append(f"  INFO [{i.field_path}]: {i.message}")
        return "\n".join(lines)

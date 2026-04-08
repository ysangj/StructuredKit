"""Full validation engine for StructuredProduct instances."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .result import ValidationResult, ValidationItem, Severity
from .consistency import run_all_consistency_checks
from .completeness import check_completeness

if TYPE_CHECKING:
    from ..models.product import StructuredProduct


class Validator:
    """Runs all validation checks on a StructuredProduct.

    Combines cross-field consistency checks (date ordering, level ranges,
    basket weights, etc.) with product-type-specific completeness checks
    (required fields per product type).

    Example:
        >>> from structuredkit.validation.validator import Validator
        >>> result = Validator.check(product)
        >>> if not result.valid:
        ...     print(result.summary())
    """

    @staticmethod
    def check(product: "StructuredProduct") -> ValidationResult:
        """Run all validation checks on the given product.

        Executes consistency checks (cross-field rules) and completeness checks
        (product-type-specific required fields) and returns a unified result.

        Args:
            product: The StructuredProduct to validate.

        Returns:
            A ValidationResult with errors, warnings, and info items found.
            ``valid`` is True only when there are zero errors.
        """
        items: list[ValidationItem] = []
        items.extend(run_all_consistency_checks(product))
        items.extend(check_completeness(product))

        errors = [i for i in items if i.severity == Severity.ERROR]
        warnings = [i for i in items if i.severity == Severity.WARNING]
        info = [i for i in items if i.severity == Severity.INFO]

        return ValidationResult(
            valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
            info=info,
        )

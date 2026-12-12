"""Deterministic eligibility, cap checks, and independent plan validator."""

from .eligibility import EligibilityResult, check_candidate_eligibility
from .validator import AllocationItem, ValidationResult, ValidationViolation, validate_plan

__all__ = [
    "AllocationItem",
    "EligibilityResult",
    "ValidationResult",
    "ValidationViolation",
    "check_candidate_eligibility",
    "validate_plan",
]

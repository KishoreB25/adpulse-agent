"""Objective-aware, cap-constrained budget allocation optimizer."""

from .allocator import CandidateEvaluation, OptimizationResult, optimize_allocations

__all__ = [
    "CandidateEvaluation",
    "OptimizationResult",
    "optimize_allocations",
]

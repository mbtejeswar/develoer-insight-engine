"""
Clarity Scoring Package

Provides six-dimensional clarity assessment for BRDs:
- Completeness
- Unambiguity
- Consistency
- Testability
- Traceability
- Historical Alignment
"""

from scoring.clarity_scorer import ClarityScorer, get_clarity_scorer, Verdict
from scoring.ambiguity_detector import AmbiguityDetector, get_ambiguity_detector

__all__ = [
    "ClarityScorer",
    "get_clarity_scorer",
    "Verdict",
    "AmbiguityDetector",
    "get_ambiguity_detector",
]

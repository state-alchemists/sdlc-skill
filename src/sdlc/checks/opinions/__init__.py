"""Opinion gates: complexity thresholds, directory proximity, and naming helpers."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002, CLI:REQ-003, CLI:REQ-004

from sdlc.checks.opinions.complexity import check_complexity_limits
from sdlc.checks.opinions.naming_rules import (
    check_identifier_casing,
    find_verb_synonym_replacement,
    is_language_idiom_exempt,
)
from sdlc.checks.opinions.proximity import check_organization_proximity

__all__ = [
    "check_complexity_limits",
    "check_identifier_casing",
    "check_organization_proximity",
    "find_verb_synonym_replacement",
    "is_language_idiom_exempt",
]

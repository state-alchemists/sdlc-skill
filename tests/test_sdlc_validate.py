#!/usr/bin/env python3
"""Regression tests for the traceability package at src/sdlc/traceability/.

The cases live in `tests/traceability_cases/`, split by subject. This runner
imports them in order and hands every `case_*` function to the shared harness:

    python3 tests/test_sdlc_validate.py

Exit 0 means every case passed; a failed assertion names the case.
"""

# SPEC: .sdlc/specs/validator/spec.md
# COVERS: VAL:REQ-001, VAL:REQ-002, VAL:REQ-003, VAL:REQ-004, VAL:REQ-005, VAL:REQ-006, VAL:REQ-007, VAL:REQ-008, VAL:REQ-009, VAL:REQ-010, VAL:REQ-011, VAL:REQ-012, VAL:REQ-013, VAL:REQ-014, VAL:REQ-015, VAL:REQ-016, VAL:REQ-017, VAL:REQ-018, VAL:REQ-019, VAL:REQ-020, VAL:REQ-021, VAL:REQ-022, VAL:REQ-023, VAL:REQ-024, VAL:NFR-001, VAL:UT-001, VAL:UT-002, VAL:UT-003, VAL:UT-004, VAL:UT-005, VAL:UT-006, VAL:UT-007, VAL:UT-008, VAL:UT-009, VAL:UT-010, VAL:UT-011, VAL:UT-012, VAL:UT-013, VAL:UT-014, VAL:UT-015, VAL:UT-016, VAL:UT-017, VAL:UT-018, VAL:UT-019, VAL:UT-020, VAL:UT-021, VAL:UT-022, VAL:UT-023,
#   VAL:REQ-026, VAL:REQ-027, VAL:REQ-028, VAL:REQ-029, VAL:REQ-030,
#   VAL:UT-025, VAL:UT-026, VAL:UT-027, VAL:UT-028, VAL:UT-029,
#   VAL:REQ-031, VAL:REQ-032, VAL:REQ-033, VAL:REQ-034,
#   VAL:UT-030, VAL:UT-031, VAL:UT-032, VAL:UT-033

from __future__ import annotations

import sys

from harness import run_cases
from traceability_cases import (
    skips_and_retirement,
    keys_and_scope,
    layouts_docs_and_exit,
    file_roles_and_comments,
    config_and_ears,
    spec_parsing_and_headings,
    comment_detection_and_ramp,
    fences_and_iac,
    functional_exemptions,
    tag_ranges,
)

CASE_MODULES = (
    skips_and_retirement,
    keys_and_scope,
    layouts_docs_and_exit,
    file_roles_and_comments,
    config_and_ears,
    spec_parsing_and_headings,
    comment_detection_and_ramp,
    fences_and_iac,
    functional_exemptions,
    tag_ranges,
)


def collect_cases(modules):
    """Return every `case_*` function from `modules`, in import order."""
    namespace = {}
    for module in modules:
        namespace.update(vars(module))
    return namespace


if __name__ == "__main__":
    sys.exit(run_cases(collect_cases(CASE_MODULES)))

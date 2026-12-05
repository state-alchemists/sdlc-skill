"""Traceability, EARS and ID-hygiene engine behind `sdlc validate`."""

# SPEC: .sdlc/specs/validator/spec.md

from __future__ import annotations

from sdlc.traceability.base import Report, SKIPPED_EXTENSIONS, read_file_text
from sdlc.traceability.config import (
    get_default_config,
    merge_config_section,
    report_config,
)
from sdlc.traceability.coverage import check_requirement_coverage
from sdlc.traceability.ears import check_ears_syntax
from sdlc.traceability.engine import main, validate_project
from sdlc.traceability.files import get_file_role, is_matching_any_glob
from sdlc.traceability.patterns import (
    FUNCTIONAL_OUTSIDE_CODE_HEADING_PATTERN,
    OUTSIDE_CODE_HEADING_PATTERN,
)
from sdlc.traceability.spec_key import resolve_feature_key
from sdlc.traceability.spec_parse import (
    check_ac_citations,
    get_spec_paths_by_slug,
    is_matching_heading,
    parse_spec,
)
from sdlc.traceability.tags import collect_traceability_tags

__all__ = [
    "FUNCTIONAL_OUTSIDE_CODE_HEADING_PATTERN",
    "OUTSIDE_CODE_HEADING_PATTERN",
    "Report",
    "SKIPPED_EXTENSIONS",
    "check_ac_citations",
    "check_ears_syntax",
    "check_requirement_coverage",
    "collect_traceability_tags",
    "get_default_config",
    "get_file_role",
    "get_spec_paths_by_slug",
    "is_matching_any_glob",
    "is_matching_heading",
    "main",
    "merge_config_section",
    "parse_spec",
    "read_file_text",
    "report_config",
    "resolve_feature_key",
    "validate_project",
]

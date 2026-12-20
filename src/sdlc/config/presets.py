"""Preset opinion configurations (`minimal`, `standard`, `strict`) for `sdlc config init`."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002

from __future__ import annotations

from typing import Any, Dict

VALID_PRESETS = ("minimal", "standard", "strict")


def build_preset_opinions(preset: str) -> Dict[str, Any]:
    """Return the toggle-able `opinions` dictionary for `preset`."""
    severity = "error" if preset == "strict" else "warning"
    is_standard = preset in ("standard", "strict")
    is_strict = preset == "strict"
    opinions = _build_size_and_complexity(severity, is_standard, is_strict)
    opinions.update(_build_org_and_naming(severity, is_standard, is_strict))
    return opinions


def _build_size_and_complexity(
    severity: str, is_standard: bool, is_strict: bool
) -> Dict[str, Any]:
    return {
        "lines": {
            "enabled": True,
            "severity": severity,
            "max_file_lines": 300,
            "max_test_file_lines": 500,
            "max_function_lines": 50,
            "max_document_lines": 250,
            "max_spec_lines": 450,
            "max_line_length": None,
            "exclude_module_docstring": False,
            "forbid_line_citations_in_docs": False,
        },
        "file_size": {
            "enabled": True,
            "severity": severity,
            "max_file_bytes": 32768,
            "max_test_file_bytes": 65536,
        },
        "complexity": {
            "enabled": is_standard,
            "severity": severity,
            "max_cyclomatic": 12,
            "max_cognitive": 15,
            "max_nesting_depth": 3,
            "max_parameters": 5,
            "forbid_bool_parameters": is_strict,
            "scope_nested_functions": True,
        },
    }


def _build_org_and_naming(
    severity: str, is_standard: bool, is_strict: bool
) -> Dict[str, Any]:
    return {
        "organization": {
            "enabled": True,
            "severity": severity,
            "max_files_per_directory": 10,
            "detect_flat_prefix_clusters": is_standard,
            "min_cluster_size": 3,
            "check_import_proximity": is_standard,
            "forbid_path_stutter": is_standard,
            "require_mirrored_tests": is_strict,
            "enforce_layout_dependencies": is_standard,
            "check_import_cycles": is_standard,
            "layers": [],
        },
        "naming": {
            "enabled": is_standard,
            "severity": "info" if is_standard and not is_strict else severity,
            "enforce_bool_prefix": True,
            "enforce_action_prefix": True,
            "forbid_context_duplication": True,
            "forbid_contractions": True,
            "check_file_stems": True,
            "check_variables_and_params": is_strict,
            "enforce_language_casing": is_strict,
            "one_verb_per_meaning": False,
            "language_idiom_exemptions": True,
            "min_identifier_length": 2,
            "max_identifier_length": 48,
        },
        "order": {
            "enabled": is_strict,
            "severity": severity,
            "public_above_private": True,
            "caller_above_callee": is_strict,
        },
        "comments": {
            "enabled": True,
            "severity": severity,
            "max_comment_ratio": 0.25,
            "check_restating_comments": True,
            "check_excuse_comments": True,
        },
    }

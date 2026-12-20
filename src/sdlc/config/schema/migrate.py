"""Migrate legacy top-level `shape`/`naming` config dicts into the `opinions` schema."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002, CLI:REQ-003

from __future__ import annotations

import copy
from typing import Any, Dict, Tuple

LINES_KEYS = (
    "max_file_lines",
    "max_test_file_lines",
    "max_function_lines",
    "max_document_lines",
    "max_spec_lines",
    "max_line_length",
)
ORGANIZATION_KEYS = (
    "max_files_per_directory",
    "max_requirements_per_file",
    "max_requirements_per_spec",
    "enforce_layout_dependencies",
    "check_import_cycles",
)
COMMENTS_KEYS = (
    "max_comment_ratio",
    "check_restating_comments",
    "check_excuse_comments",
)


def is_legacy_config_dict(raw: Dict[str, Any]) -> bool:
    """True when `raw` uses legacy top-level `shape` or `naming` instead of `opinions`."""
    return "opinions" not in raw and ("shape" in raw or "naming" in raw)


def migrate_legacy_config_dict(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Return a migrated copy moving legacy `shape` and `naming` into `opinions`."""
    migrated = copy.deepcopy(raw)
    if "opinions" in migrated:
        return migrated
    shape = migrated.pop("shape", None)
    naming = migrated.pop("naming", None)
    opinions: Dict[str, Any] = {}
    if isinstance(shape, dict):
        _migrate_shape_into_opinions(shape, opinions)
    elif shape is not None:
        opinions["lines"] = shape
    if isinstance(naming, dict):
        opinions["naming"] = dict(naming)
    elif naming is not None:
        opinions["naming"] = naming
    if opinions:
        migrated["opinions"] = opinions
    return migrated


def _migrate_shape_into_opinions(
    shape: Dict[str, Any], opinions: Dict[str, Any]
) -> None:
    enabled = shape.get("enabled", True)
    severity = shape.get("severity", "warning")
    allow = dict(shape["allow"]) if isinstance(shape.get("allow"), dict) else {}
    opinions["lines"] = _build_opinion_block(
        shape, LINES_KEYS, enabled, severity, allow
    )
    opinions["organization"] = _build_opinion_block(
        shape, ORGANIZATION_KEYS, enabled, severity, allow
    )
    opinions["comments"] = _build_opinion_block(
        shape, COMMENTS_KEYS, enabled, severity, allow
    )
    opinions["order"] = _build_order_block(shape, enabled, severity, allow)


def _build_opinion_block(
    shape: Dict[str, Any],
    keys: Tuple[str, ...],
    enabled: Any,
    severity: Any,
    allow: Dict[str, str],
) -> Dict[str, Any]:
    block: Dict[str, Any] = {"enabled": enabled, "severity": severity}
    for key in keys:
        if key in shape:
            block[key] = shape[key]
    if allow:
        block["allow"] = dict(allow)
    return block


def _build_order_block(
    shape: Dict[str, Any], enabled: Any, severity: Any, allow: Dict[str, str]
) -> Dict[str, Any]:
    pub = bool(shape.get("public_above_private", False))
    caller = bool(shape.get("caller_above_callee", False))
    block: Dict[str, Any] = {
        "enabled": bool(enabled) and (pub or caller),
        "severity": severity,
        "public_above_private": pub,
        "caller_above_callee": caller,
    }
    if allow:
        block["allow"] = dict(allow)
    return block

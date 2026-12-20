"""Declared `## Code Layout` verification."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-004

from __future__ import annotations

from pathlib import Path
from typing import Any, List, Optional, Set

from sdlc.artifacts.layout import get_code_layout_paths, is_path_covered_by_layout
from sdlc.checks.finding import CheckReport
from sdlc.checks.shape.files import to_relative
from sdlc.checks.shape.report import emit
from sdlc.checks.traceability import TraceabilityContext
from sdlc.config.schema import EngineConfig


def check_declared_layouts(
    root: Path,
    engine_config: EngineConfig,
    context: TraceabilityContext,
    report: CheckReport,
    only_feature: Optional[str] = None,
) -> None:
    """Verify each spec's `## Code Layout` paths exist and cover tagged source files."""
    severity = "error" if engine_config.shape.severity == "error" else "warning"
    for slug, spec in sorted(context.specs_by_slug.items()):
        if only_feature and slug != only_feature:
            continue
        spec_path = Path(spec["path"])
        try:
            spec_text = spec_path.read_text(encoding="utf-8")
        except OSError:
            continue
        declared = get_code_layout_paths(spec_text)
        if not declared:
            continue
        relative = to_relative(root, spec_path)
        _check_paths_exist(root, declared, relative, severity, report)
        _check_tagged_files_under_layout(
            spec.get("feature_key"), declared, context.tags, severity, report
        )


def _check_paths_exist(
    root: Path, declared: List[str], relative: str, severity: str, report: CheckReport
) -> None:
    for path_str in declared:
        if not (root / path_str.rstrip("/")).exists():
            emit(
                report,
                severity,
                "layout-missing",
                "Code Layout declares '%s', which does not exist." % path_str,
                relative,
                "create %s, or correct the path in the spec's `## Code Layout` table"
                % path_str,
            )


def _check_tagged_files_under_layout(
    feature_key: Optional[str],
    declared: List[str],
    tags: List[Any],
    severity: str,
    report: CheckReport,
) -> None:
    if not feature_key:
        return
    checked: Set[str] = set()
    for tag in tags:
        if tag.kind != "IMPLEMENTS" or tag.role != "source":
            continue
        if tag.feature_key != feature_key or tag.relative_path in checked:
            continue
        checked.add(tag.relative_path)
        if not is_path_covered_by_layout(tag.relative_path, declared):
            emit(
                report,
                severity,
                "layout-undeclared",
                "Tagged source file for %s sits outside declared Code Layout (%s)."
                % (feature_key, ", ".join(declared)),
                tag.relative_path,
                "move %s under %s, or add its directory to the spec's `## Code Layout`"
                % (tag.relative_path, declared[0]),
            )

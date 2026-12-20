"""The facts `sdlc status` reports: counts, never judgements."""

# SPEC: .sdlc/specs/project-status/spec.md
# IMPLEMENTS: STATUS:REQ-004

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List

from sdlc.checks.shape.files import collect_project_files
from sdlc.checks.traceability import TraceabilityContext
from sdlc.spec_status import STATUS_DRAFT


def get_project_specs(
    root: Path, context: TraceabilityContext, foreign: List[Dict[str, str]]
) -> Dict[str, Dict[str, Any]]:
    """Return the parsed SDLC specs by slug, without the ones a Spec Kit row claims."""
    claimed = [
        item["path"].replace("/", os.sep) + os.sep
        for item in foreign
        if item["kind"] == "speckit"
    ]
    specs = {}
    for slug, spec in context.specs_by_slug.items():
        relative = os.path.relpath(spec["path"], str(root)) + os.sep
        if not any(relative.startswith(prefix) for prefix in claimed):
            specs[slug] = spec
    return specs


def collect_facts(
    root: Path,
    context: TraceabilityContext,
    specs: Dict[str, Dict[str, Any]],
    foreign: List[Dict[str, str]],
) -> Dict[str, Any]:
    """Count source, test and traced files and specs per status. Runs no test."""
    files = collect_project_files(root, context)
    traced_paths = {
        tag.relative_path
        for tag in context.tags
        if tag.kind == "IMPLEMENTS" and tag.role == "source"
    }
    source_paths = [path for path, role in files if role == "source"]
    drafts = sum(1 for spec in specs.values() if spec["status"] == STATUS_DRAFT)
    return {
        "source": len(source_paths),
        "tests": sum(1 for _, role in files if role == "test"),
        "traced": sum(1 for path in source_paths if path in traced_paths),
        "specs": {"draft": drafts, "approved": len(specs) - drafts},
        "tests_run": False,
        "foreign": foreign,
    }

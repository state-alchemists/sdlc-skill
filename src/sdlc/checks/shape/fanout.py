"""Directory fan-out: how many source files one directory may hold."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002

from __future__ import annotations

import collections
import os
from typing import List, Tuple

from sdlc.checks.finding import CheckReport
from sdlc.checks.shape.exempt import find_shape_exemption
from sdlc.checks.shape.report import emit, get_allow_fix
from sdlc.config.schema import ShapeConfig

BARREL_FILENAMES = frozenset(
    {"__init__.py", "index.js", "index.ts", "index.tsx", "mod.rs"}
)


def check_directory_fanout(
    scanned: List[Tuple[str, str]],
    shape: ShapeConfig,
    severity: str,
    report: CheckReport,
) -> None:
    """Report directories holding more than `max_files_per_directory` source files.

    Only source files count: documentation carries its hierarchy in the paths the
    conventions fix (`adr/`, `specs/<slug>/`, `reviews/<slug>/`), so a flat doc
    folder is a layout choice, not a fan-out violation.
    """
    limit = shape.max_files_per_directory
    if limit is None:
        return
    counts: collections.Counter = collections.Counter()
    for relative, role in scanned:
        if role != "source" or os.path.basename(relative) in BARREL_FILENAMES:
            continue
        counts[os.path.dirname(relative) or "."] += 1
    for directory, count in sorted(counts.items()):
        if count <= limit:
            continue
        reason = find_shape_exemption(directory, shape.allow)
        if reason is not None:
            report.add_info(
                "shape-exempt",
                "dir-fanout suppressed (%d > %d source files): %s"
                % (count, limit, reason),
                directory,
            )
            continue
        emit(
            report,
            severity,
            "dir-fanout",
            "Directory holds %d source files (limit %d); group by responsibility."
            % (count, limit),
            directory,
            get_allow_fix("organization", directory, "move files into subdirectories"),
        )

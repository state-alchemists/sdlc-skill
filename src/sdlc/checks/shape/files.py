"""Finding the files a shape rule may speak about."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002

from __future__ import annotations

import os
from pathlib import Path
from typing import List, Optional, Tuple

from sdlc.checks.traceability import TraceabilityContext


def collect_project_files(
    root: Path, context: TraceabilityContext
) -> List[Tuple[str, str]]:
    """Return `(relative_path, role)` for every non-skipped source or test file."""
    validator = context.validator_module
    if validator is None:
        return []
    config = context.validator_config
    skip_directories = set(config["scan"]["skip_directories"]) - set(
        config["scan"]["scan_directories"]
    )
    unowned = config["layout"]["generated_globs"] + config["layout"]["vendored_globs"]
    results: List[Tuple[str, str]] = []
    for directory, subdirectories, filenames in os.walk(str(root)):
        subdirectories[:] = sorted(
            name for name in subdirectories if name not in skip_directories
        )
        for filename in sorted(filenames):
            if os.path.splitext(filename)[1].lower() in validator.SKIPPED_EXTENSIONS:
                continue
            relative = to_relative(root, Path(directory) / filename)
            if validator.is_matching_any_glob(relative, unowned):
                continue
            role = validator.get_file_role(relative, config)
            if role in ("source", "test"):
                results.append((relative, role))
    return results


def count_lines(path: Path) -> Optional[int]:
    """Return the line count, or None when the file cannot be read."""
    try:
        return len(path.read_text(encoding="utf-8", errors="replace").splitlines())
    except OSError:
        return None


def to_relative(root: Path, path: Path) -> str:
    """Render `path` relative to `root`, always with forward slashes."""
    return os.path.relpath(str(path), str(root)).replace("\\", "/")

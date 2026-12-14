"""Finding the files a shape rule may speak about."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002

from __future__ import annotations

import fnmatch
import os
import subprocess
from pathlib import Path
from typing import List, Optional, Sequence, Set, Tuple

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


def get_changed_files(root: Path, diff_ref: str = "HEAD") -> Optional[Set[str]]:
    """Return repo-relative POSIX paths changed vs `diff_ref` (plus untracked for HEAD)."""
    if not (Path(root) / ".git").exists():
        return None
    changed: Set[str] = set()
    diff_cmd = ["git", "diff", "--name-only", diff_ref]
    completed = subprocess.run(diff_cmd, cwd=str(root), capture_output=True, text=True)
    if completed.returncode != 0:
        return None
    for line in completed.stdout.splitlines():
        cleaned = line.strip().replace("\\", "/")
        if cleaned:
            changed.add(cleaned)
    if diff_ref == "HEAD":
        untracked = subprocess.run(
            ["git", "ls-files", "--others", "--exclude-standard"],
            cwd=str(root),
            capture_output=True,
            text=True,
        )
        if untracked.returncode == 0:
            for line in untracked.stdout.splitlines():
                cleaned = line.strip().replace("\\", "/")
                if cleaned:
                    changed.add(cleaned)
    return changed


def filter_scanned_files(
    scanned: List[Tuple[str, str]],
    changed_files: Optional[Set[str]] = None,
    path_globs: Optional[Sequence[str]] = None,
) -> List[Tuple[str, str]]:
    """Restrict `(relative_path, role)` pairs to changed files and/or matching path globs."""
    filtered = scanned
    if changed_files is not None:
        filtered = [(rel, role) for rel, role in filtered if rel in changed_files]
    if path_globs:
        filtered = [
            (rel, role)
            for rel, role in filtered
            if any(_is_matching_scope_pattern(rel, pat) for pat in path_globs)
        ]
    return filtered


def _is_matching_scope_pattern(relative: str, pattern: str) -> bool:
    norm = pattern.replace("\\", "/").strip("/")
    if not norm:
        return True
    if relative == norm or relative.startswith(norm + "/"):
        return True
    return fnmatch.fnmatchcase(relative, norm) or fnmatch.fnmatchcase(
        os.path.basename(relative), norm
    )

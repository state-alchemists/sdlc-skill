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
from sdlc.scan_scope import remove_nested_checkouts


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
        subdirectories[:] = remove_nested_checkouts(
            directory,
            sorted(name for name in subdirectories if name not in skip_directories),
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
    changed, _ = resolve_changed_files(root, diff_ref)
    return changed


def resolve_changed_files(
    root: Path, diff_ref: str = "HEAD"
) -> Tuple[Optional[Set[str]], Optional[str]]:
    """Return `(changed_paths, error_message)` for `diff_ref` (plus untracked for HEAD)."""
    root_path = Path(root)
    if not (root_path / ".git").exists():
        return (
            None,
            "Cannot resolve --diff '%s': no Git repository found at %s."
            % (diff_ref, root_path),
        )
    try:
        completed = subprocess.run(
            ["git", "diff", "--name-only", get_diff_base(root_path, diff_ref)],
            cwd=str(root_path),
            capture_output=True,
            text=True,
        )
    except OSError as error:
        return None, "Cannot resolve --diff '%s': %s" % (diff_ref, error)
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()
        suffix = ": %s" % detail if detail else ""
        return None, "Invalid git diff reference '%s'%s" % (diff_ref, suffix)
    changed: Set[str] = set()
    for line in completed.stdout.splitlines():
        cleaned = line.strip().replace("\\", "/")
        if cleaned:
            changed.add(cleaned)
    if diff_ref == "HEAD":
        changed.update(list_untracked_files(root_path))
    return changed, None


def get_diff_base(root: Path, diff_ref: str = "HEAD") -> str:
    """Return `diff_ref`, or the empty tree when it is HEAD and nothing is committed yet.

    Against the empty tree every tracked file is new, which is what a first review
    of a repository with no commit means.
    """
    if diff_ref != "HEAD":
        return diff_ref
    try:
        head = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", "HEAD"],
            cwd=str(root),
            capture_output=True,
            text=True,
        )
        if head.returncode == 0:
            return diff_ref
        tree = subprocess.run(
            ["git", "hash-object", "-t", "tree", "--stdin"],
            cwd=str(root),
            input="",
            capture_output=True,
            text=True,
        )
    except OSError:
        return diff_ref
    return tree.stdout.strip() if tree.returncode == 0 else diff_ref


def list_untracked_files(root: Path) -> List[str]:
    """Return sorted repo-relative POSIX paths of untracked non-ignored files."""
    if not (Path(root) / ".git").exists():
        return []
    try:
        completed = subprocess.run(
            ["git", "ls-files", "--others", "--exclude-standard"],
            cwd=str(root),
            capture_output=True,
            text=True,
        )
    except OSError:
        return []
    if completed.returncode != 0:
        return []
    files = [
        line.strip().replace("\\", "/")
        for line in completed.stdout.splitlines()
        if line.strip()
    ]
    return sorted(set(files))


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
            if any(is_matching_scope_pattern(rel, pat) for pat in path_globs)
        ]
    return filtered


def is_matching_scope_pattern(relative: str, pattern: str) -> bool:
    """Return whether `relative` matches a scoped directory, path glob, or basename."""
    norm = pattern.replace("\\", "/").strip("/")
    if not norm:
        return True
    if relative == norm or relative.startswith(norm + "/"):
        return True
    return fnmatch.fnmatchcase(relative, norm) or fnmatch.fnmatchcase(
        os.path.basename(relative), norm
    )

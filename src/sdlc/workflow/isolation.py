"""Proving a review was read-only: a worktree fingerprint around the runner."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-009

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

from sdlc.checks.shape.files import get_diff_base, list_untracked_files
from sdlc.traceability.base import SKIPPED_DIRECTORIES

# A larger untracked file is fingerprinted by size and modification time, not read.
MAX_HASHED_BYTES = 8 * 1024 * 1024


def check_review_isolation(root, fingerprint, judgement_checks, provenance):
    """Fail a review whose reviewer changed the worktree; PARTIAL without git."""
    if fingerprint is None:
        judgement_checks.append(
            {
                "name": "Reviewer Isolation",
                "status": "PARTIAL",
                "notes": "No git repository; a read-only review cannot be proven.",
            }
        )
        return judgement_checks, provenance
    after = get_worktree_fingerprint(root)
    if after is not None and after != fingerprint:
        judgement_checks.append(
            {
                "name": "Reviewer Isolation",
                "status": "FAIL",
                "notes": "The reviewer changed the worktree; a review must be read-only.",
            }
        )
        return judgement_checks, provenance + "-mutated"
    return judgement_checks, provenance


def get_worktree_fingerprint(root):
    """Hash HEAD, the status, the diff and every untracked file, or None without git."""
    if not (Path(root) / ".git").exists():
        return None
    parts = []
    base = get_diff_base(Path(root))
    for arguments in (
        ["rev-parse", base],
        ["status", "--porcelain"],
        ["diff", base],
    ):
        completed = subprocess.run(
            ["git"] + arguments,
            cwd=str(root),
            capture_output=True,
            text=True,
        )
        if completed.returncode != 0:
            return None
        parts.append(completed.stdout)
    digest = hashlib.sha256()
    for part in parts:
        digest.update(part.encode("utf-8"))
    digest.update(_build_untracked_digest(Path(root)).encode("utf-8"))
    return digest.hexdigest()


def _build_untracked_digest(root: Path) -> str:
    """Hash each untracked file's path and content, sorted; `status` alone shows only names.

    Files git ignores are not listed, and files below a directory the scan skips
    (`node_modules`, caches) are left out, so tool output cannot fail a review.
    """
    digest = hashlib.sha256()
    for relative in list_untracked_files(root):
        if SKIPPED_DIRECTORIES & set(relative.split("/")[:-1]):
            continue
        digest.update(b"\0" + relative.encode("utf-8") + b"\0")
        try:
            info = (root / relative).stat()
            if info.st_size > MAX_HASHED_BYTES:
                digest.update(b"%d:%d" % (info.st_size, info.st_mtime_ns))
            else:
                digest.update((root / relative).read_bytes())
        except OSError:
            digest.update(b"unreadable")
    return digest.hexdigest()

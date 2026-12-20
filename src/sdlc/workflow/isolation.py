"""Proving a review was read-only: a worktree fingerprint around the runner."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-009

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

from sdlc.checks.shape.files import get_diff_base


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
    """Hash HEAD, the working tree status, and the full diff, or None without git."""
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
    return digest.hexdigest()

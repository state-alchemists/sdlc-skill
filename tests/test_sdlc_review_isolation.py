#!/usr/bin/env python3
"""Reviewer Isolation: a reviewer that changes any file, tracked or not, fails the review."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# COVERS: CLI:REQ-009, CLI:UT-022

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.agents.any_runner import AgentRequest, AgentResult
from sdlc.workflow import isolation
from sdlc.workflow.review import VERDICT_REQUEST_CHANGES, run_review_workflow
from test_sdlc_checks import _seed_minimal_project
from test_sdlc_workflow import _ScriptedRunner

PASSING_REVIEW = json.dumps(
    {
        "checks": [{"name": "Correctness", "status": "PASS", "notes": "ok"}],
        "findings": [],
    }
)


def make_committed_project(root: Path) -> None:
    """A committed project with an untracked source file and an untracked cache file."""
    _seed_minimal_project(root)
    for arguments in (
        ["init", "-q"],
        ["config", "user.email", "t@e.com"],
        ["config", "user.name", "T"],
        ["add", "."],
        ["commit", "-q", "-m", "seed"],
    ):
        subprocess.run(["git", *arguments], cwd=str(root), check=True)
    (root / "new_feature.py").write_text("value = 1\n", encoding="utf-8")
    (root / "node_modules").mkdir()
    (root / "node_modules" / "dep.js").write_text("a\n", encoding="utf-8")


def review_with(root: Path, action):
    """Run a review whose mock reviewer calls `action(root)` and approves."""

    def _run(_request: AgentRequest, _attempt: int) -> AgentResult:
        action(root)
        return AgentResult(0, PASSING_REVIEW, "mock", "fresh-isolated-mock")

    return run_review_workflow(root, runner=_ScriptedRunner(_run), with_tests=False)


def case_a_reviewer_that_changes_an_untracked_file_fails_isolation():
    """UT-022: rewriting a new, untracked file is caught; so are creating one and a read-only run."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        make_committed_project(root)
        quiet = review_with(root, lambda _root: None)
        assert "mutated" not in quiet.provenance, quiet.to_dict()

        rewrite = lambda r: (r / "new_feature.py").write_text(
            "value = 2\n"
        )  # noqa: E731
        edited = review_with(root, rewrite)
        assert "mutated" in edited.provenance, edited.to_dict()
        assert edited.verdict == VERDICT_REQUEST_CHANGES, edited.to_dict()

        create = lambda r: (r / "extra.py").write_text("x = 1\n")  # noqa: E731
        created = review_with(root, create)
        assert "mutated" in created.provenance, created.to_dict()


def case_a_cache_in_a_skipped_directory_does_not_fail_isolation():
    """UT-022: tool output below a skipped directory is not hashed, so it cannot sink a review."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        make_committed_project(root)
        touch = lambda r: (r / "node_modules" / "dep.js").write_text(
            "b\n"
        )  # noqa: E731
        result = review_with(root, touch)
        assert "mutated" not in result.provenance, result.to_dict()


def case_a_file_over_the_size_limit_is_fingerprinted_by_size_and_time():
    """UT-022: a large untracked file is not read whole, yet a rewrite of it still shows."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        make_committed_project(root)
        big = root / "big.dat"
        big.write_text("a" * 40, encoding="utf-8")
        isolation.MAX_HASHED_BYTES, kept = 10, isolation.MAX_HASHED_BYTES
        try:

            def rewrite(r: Path) -> None:
                big.write_text("b" * 40, encoding="utf-8")
                stamp = big.stat().st_mtime_ns + 5 * 10**9
                os.utime(str(big), ns=(stamp, stamp))

            result = review_with(root, rewrite)
        finally:
            isolation.MAX_HASHED_BYTES = kept
        assert "mutated" in result.provenance, result.to_dict()


if __name__ == "__main__":
    sys.exit(run_cases(globals()))

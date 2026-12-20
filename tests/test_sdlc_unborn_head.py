#!/usr/bin/env python3
"""A repository with no commit yet: `--diff` and `sdlc review` see every file as new."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# COVERS: CLI:REQ-001, CLI:REQ-009, CLI:UT-021

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.agents.any_runner import AgentRequest, AgentResult
from sdlc.checks.runner import run_checks
from sdlc.workflow.review import VERDICT_REQUEST_CHANGES, run_review_workflow
from test_sdlc_checks import _seed_minimal_project
from test_sdlc_workflow import _ScriptedRunner

PASSING_REVIEW = json.dumps(
    {
        "checks": [{"name": "Correctness", "status": "PASS", "notes": "ok"}],
        "findings": [],
    }
)


def make_unborn_project(root: Path) -> None:
    """A git repository with a staged file, an untracked file and no commit."""
    _seed_minimal_project(root, shape_config={"enabled": True, "max_file_lines": 5})
    subprocess.run(["git", "init", "-q"], cwd=str(root), check=True)
    (root / "staged.py").write_text("value = 1\n" * 10, encoding="utf-8")
    subprocess.run(["git", "add", "staged.py"], cwd=str(root), check=True)
    (root / "untracked.py").write_text("other = 2\n" * 10, encoding="utf-8")


def case_diff_check_with_no_commit_counts_every_file_as_changed():
    """UT-021: `--diff` on an unborn HEAD is no `diff-scope` error; staged and untracked files are checked."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        make_unborn_project(root)
        report = run_checks(
            root, diff_ref="HEAD", with_map_checkers=False, with_external_gates=False
        )
        assert not [
            f for f in report.findings if f.check == "diff-scope"
        ], report.findings
        measured = {f.location for f in report.findings if f.check == "file-length"}
        assert {"staged.py", "untracked.py"} <= measured, report.findings


def case_review_with_no_commit_reads_the_working_tree():
    """UT-021: the reviewer is shown every file, and an edit it makes is still caught."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        make_unborn_project(root)
        prompts = []

        def _read_only(request: AgentRequest, _attempt: int) -> AgentResult:
            prompts.append(request.prompt)
            return AgentResult(0, PASSING_REVIEW, "mock", "fresh-isolated-mock")

        result = run_review_workflow(
            root, runner=_ScriptedRunner(_read_only), with_tests=False
        )
        assert not any(
            f.check == "diff-scope" for f in result.checks.findings
        ), result.to_dict()
        assert len(prompts) == 1, "the reviewer should have run"
        assert "+++ b/staged.py" in prompts[0], prompts[0]
        assert "+++ b/untracked.py" in prompts[0], prompts[0]

        def _editing(request: AgentRequest, _attempt: int) -> AgentResult:
            (root / "staged.py").write_text("changed = 3\n", encoding="utf-8")
            return AgentResult(0, PASSING_REVIEW, "mock", "fresh-isolated-mock")

        edited = run_review_workflow(
            root, runner=_ScriptedRunner(_editing), with_tests=False
        )
        assert edited.verdict == VERDICT_REQUEST_CHANGES, edited.to_dict()
        assert "mutated" in edited.provenance, edited.provenance


if __name__ == "__main__":
    sys.exit(run_cases(globals()))

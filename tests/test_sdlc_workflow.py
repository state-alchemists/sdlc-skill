#!/usr/bin/env python3
"""Unit tests for key claims, delta promotion, and implement/review workflows."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# COVERS: CLI:REQ-007, CLI:REQ-008, CLI:REQ-009, CLI:UT-007, CLI:UT-008, CLI:UT-009

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable, List

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.agents.any_runner import AgentRequest, AgentResult, AnyAgentRunner, SDLC_DEPTH_ENV
from sdlc.artifacts.keys import claim_feature_key
from sdlc.artifacts.promote import promote_quickfix_delta
from sdlc.checks.finding import EXIT_CLEAN, EXIT_ERRORS, EXIT_WARNINGS
from sdlc.workflow.implement import EXIT_BLOCKED, run_implement_workflow
from sdlc.workflow.review import (
    VERDICT_APPROVE,
    VERDICT_COMMENT,
    VERDICT_REQUEST_CHANGES,
    run_review_workflow,
)


class _ScriptedRunner(AnyAgentRunner):
    def __init__(
        self,
        callback: Callable[[AgentRequest, int], AgentResult],
        name: str = "mock",
    ) -> None:
        self._callback = callback
        self._name = name
        self.calls: List[AgentRequest] = []

    def get_name(self) -> str:
        return self._name

    def run(self, request: AgentRequest) -> AgentResult:
        self.calls.append(request)
        return self._callback(request, len(self.calls))


def case_key_claim_and_quickfix_promotion_are_deterministic():
    """Key claim rejects collisions; delta promotion updates spec.md and archives delta."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        ok, _ = claim_feature_key(root, "AUTH", "User Auth")
        assert ok
        same_ok, _ = claim_feature_key(root, "AUTH", "user-auth")
        assert same_ok
        dup_ok, dup_msg = claim_feature_key(root, "AUTH", "Billing")
        assert not dup_ok and "already claimed" in dup_msg

        spec_dir = root / ".sdlc" / "specs" / "user-auth"
        spec_dir.mkdir(parents=True)
        spec_file = spec_dir / "spec.md"
        spec_file.write_text(
            "# Feature Spec: User Auth\n\n**Feature Key:** AUTH\n\n## Requirements\n"
            "- `REQ-001` (AC-001): The system SHALL hash passwords.\n"
            "- `REQ-002` (AC-001): The system SHALL support legacy MD5.\n\n"
            "## Test Plan\n",
            encoding="utf-8",
        )
        delta_file = spec_dir / "quickfix-2026-12-05T00-00-00Z.md"
        delta_file.write_text(
            "**Promoted**: no\n\n"
            "## ADDED\n"
            "- `REQ-003` (AC-001): The system SHALL enforce 12-char minimums.\n\n"
            "## MODIFIED\n"
            "- `REQ-001` (AC-001): The system SHALL hash passwords with Argon2id.\n\n"
            "## REMOVED\n"
            "- `REQ-002`: insecure hash retired\n",
            encoding="utf-8",
        )
        promoted, summary = promote_quickfix_delta(delta_file, today="2026-12-05")
        assert promoted, summary
        spec_text = spec_file.read_text(encoding="utf-8")
        assert "Argon2id" in spec_text
        assert "REQ-003" in spec_text
        assert "REMOVED (2026-12-05) — insecure hash retired" in spec_text
        assert not delta_file.exists()
        assert (spec_dir / "archive" / delta_file.name).is_file()


def case_implement_workflow_reverts_sdlc_edits_retries_and_guards_depth():
    """Implement workflow reverts `.sdlc/` edits, succeeds on retry, and blocks recursion."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _init_git_project(root)

        def _act(req: AgentRequest, attempt: int) -> AgentResult:
            if attempt == 1:
                (root / ".sdlc" / "specs" / "demo" / "spec.md").write_text(
                    "tampered\n", encoding="utf-8"
                )
                return AgentResult(0, "tried to edit spec", "mock", "mock")
            (root / "app" / "core.py").write_text(
                "# SPEC: .sdlc/specs/demo/spec.md\n# IMPLEMENTS: DEMO:REQ-001\ndef run():\n    return 1\n",
                encoding="utf-8",
            )
            (root / "tests" / "test_core.py").write_text(
                "# COVERS: DEMO:REQ-001, DEMO:UT-001\ndef test_demo():\n    assert True\n",
                encoding="utf-8",
            )
            return AgentResult(0, "implemented", "mock", "mock")

        runner = _ScriptedRunner(_act)
        result = run_implement_workflow(root, "demo", runner=runner, with_tests=False)
        assert result.exit_code == EXIT_CLEAN, result.to_dict()
        assert result.attempts == 2
        assert ".sdlc/specs/demo/spec.md" in result.sdlc_violations
        assert "tampered" not in (root / ".sdlc" / "specs" / "demo" / "spec.md").read_text(
            encoding="utf-8"
        )

        prev = os.environ.get(SDLC_DEPTH_ENV)
        os.environ[SDLC_DEPTH_ENV] = "1"
        try:
            blocked = run_implement_workflow(root, "demo", runner=runner, with_tests=False)
            assert blocked.exit_code == EXIT_BLOCKED
        finally:
            if prev is None:
                os.environ.pop(SDLC_DEPTH_ENV, None)
            else:
                os.environ[SDLC_DEPTH_ENV] = prev


def case_review_workflow_runs_checks_isolates_runner_and_maps_verdict():
    """Review runs deterministic checks first, isolates reviewer, and maps verdicts in Python."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _init_git_project(root, with_code=True)

        pass_payload = json.dumps(
            {
                "checks": [
                    {"name": "Correctness", "status": "PASS", "notes": "app/core.py:3"},
                    {"name": "Code Shape", "status": "PASS", "notes": "clean"},
                ],
                "findings": [],
            }
        )
        fresh_runner = _ScriptedRunner(
            lambda req, _: AgentResult(0, pass_payload, "mock", "fresh-isolated-mock")
        )
        approved = run_review_workflow(
            root, "demo", runner=fresh_runner, with_tests=False
        )
        assert approved.verdict == VERDICT_APPROVE, approved.to_dict()
        assert approved.exit_code == EXIT_CLEAN
        assert fresh_runner.calls[0].fresh_session is True
        assert fresh_runner.calls[0].read_only is True
        report_text = (root / approved.report_path).read_text(encoding="utf-8")
        assert "## Verification Evidence" in report_text
        assert "Gate candidate" in report_text

        in_session_runner = _ScriptedRunner(
            lambda req, _: AgentResult(0, pass_payload, "mock", "in-session")
        )
        capped = run_review_workflow(
            root, "demo", runner=in_session_runner, with_tests=False, write_report=False
        )
        assert capped.verdict == VERDICT_COMMENT
        assert capped.exit_code == EXIT_WARNINGS

        fail_payload = json.dumps(
            {
                "checks": [
                    {"name": "Code Shape", "status": "FAIL", "notes": "bad naming"}
                ],
                "findings": [
                    {
                        "severity": "HIGH",
                        "file": "app/core.py",
                        "issue": "workaround comment",
                        "consequence": "copied by agents",
                        "how_to_detect": "review",
                        "gate_candidate": "scripts/check_no_workaround.py",
                    }
                ],
            }
        )
        fail_runner = _ScriptedRunner(
            lambda req, _: AgentResult(0, fail_payload, "mock", "fresh-isolated-mock")
        )
        rejected = run_review_workflow(
            root, "demo", runner=fail_runner, with_tests=False, write_report=False
        )
        assert rejected.verdict == VERDICT_REQUEST_CHANGES
        assert rejected.exit_code == EXIT_ERRORS


def case_review_fails_when_the_reviewer_edits_the_worktree():
    """A review is read-only; a reviewer that writes is a failed review."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _init_git_project(root, with_code=True)
        payload = json.dumps(
            {"checks": [{"name": "Correctness", "status": "PASS", "notes": "ok"}], "findings": []}
        )

        def tamper(request, _):
            (request.working_dir / "app" / "core.py").write_text(
                "# tampered by the reviewer\n", encoding="utf-8"
            )
            return AgentResult(0, payload, "mock", "fresh-isolated-mock")

        result = run_review_workflow(
            root, "demo", runner=_ScriptedRunner(tamper), with_tests=False, write_report=False
        )
        assert result.verdict == VERDICT_REQUEST_CHANGES, result.to_dict()
        assert any(
            item.get("name") == "Reviewer Isolation" and item.get("status") == "FAIL"
            for item in result.judgement_checks
        ), result.judgement_checks


def _init_git_project(root: Path, with_code: bool = False) -> None:
    (root / ".sdlc" / "specs" / "demo").mkdir(parents=True)
    (root / "app").mkdir()
    (root / "tests").mkdir()
    (root / ".sdlc" / "config.json").write_text(
        '{"gate": {"enforce_tag_roles": true}}\n', encoding="utf-8"
    )
    (root / ".sdlc" / "specs" / "demo" / "spec.md").write_text(
        "# Feature Spec: Demo\n\n**Feature Key:** DEMO\n\n## Requirements\n"
        "- `REQ-001`: The system SHALL respond cleanly.\n\n## Test Plan\n"
        "### Unit Tests\n| ID | Req | Test Name | Input | Expected |\n"
        "|----|-----|-----------|-------|----------|\n"
        "| UT-001 | REQ-001 | test_demo | x | ok |\n",
        encoding="utf-8",
    )
    if with_code:
        (root / "app" / "core.py").write_text(
            "# SPEC: .sdlc/specs/demo/spec.md\n# IMPLEMENTS: DEMO:REQ-001\ndef run():\n    return 1\n",
            encoding="utf-8",
        )
        (root / "tests" / "test_core.py").write_text(
            "# COVERS: DEMO:REQ-001, DEMO:UT-001\ndef test_demo():\n    assert True\n",
            encoding="utf-8",
        )
    subprocess.run(["git", "init", "-q"], cwd=str(root), check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(root), check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=str(root), check=True)
    subprocess.run(["git", "add", "."], cwd=str(root), check=True)
    subprocess.run(["git", "commit", "-q", "-m", "seed"], cwd=str(root), check=True)


if __name__ == "__main__":
    sys.exit(run_cases(globals()))

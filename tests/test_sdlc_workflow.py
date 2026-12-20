#!/usr/bin/env python3
"""Unit tests for key claims, delta promotion, and implement/review workflows."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# COVERS: CLI:REQ-007, CLI:REQ-008, CLI:REQ-009, CLI:UT-007, CLI:UT-008, CLI:UT-009, CLI:UT-019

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
from sdlc.agents.any_runner import (
    AgentRequest,
    AgentResult,
    AnyAgentRunner,
    SDLC_DEPTH_ENV,
)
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


def case_promote_reads_letter_and_number_requirement_ids():
    """A `REQ-A001` bullet in a delta used to be skipped without a word."""
    with tempfile.TemporaryDirectory() as tmp:
        spec_dir = Path(tmp) / ".sdlc" / "specs" / "demo"
        spec_dir.mkdir(parents=True)
        spec_file = spec_dir / "spec.md"
        spec_file.write_text(
            "# Feature Spec: Demo\n\n**Feature Key:** DEMO\n\n## Requirements\n"
            "- `REQ-A001` (AC-001): The system SHALL hash passwords.\n\n"
            "## Test Plan\n",
            encoding="utf-8",
        )
        delta_file = spec_dir / "quickfix-2026-12-05T00-00-00Z.md"
        delta_file.write_text(
            "**Promoted**: no\n\n## MODIFIED\n"
            "- `REQ-A001` (AC-001): The system SHALL hash passwords with Argon2id.\n",
            encoding="utf-8",
        )
        promoted, summary = promote_quickfix_delta(delta_file, today="2026-12-05")
        assert promoted, summary
        assert "Argon2id" in spec_file.read_text(encoding="utf-8")


TEMPLATE_DELTA = """**Promoted**: no

## Requirements Delta
### ADDED
- `REQ-004` (AC-001): The system SHALL lock an account after 5 failures.
#### Requirements With No In-Code Verification
- `REQ-005` (AC-002): The guide SHALL name the lockout period.

### MODIFIED
- `REQ-001` — was: "The system SHALL hash passwords."
- `REQ-001` — now: "The system SHALL hash passwords with Argon2id."

### REMOVED
- `REQ-002` — reason: insecure hash retired

## Test Delta
### ADDED
- `UT-003`: case_lockout_after_five_failures — covers AUTH:REQ-004
- `IT-002`: case_login_flow_locks — covers AUTH:REQ-004, AUTH:REQ-001

### MODIFIED
- `UT-001` — updated expectation: Argon2id
"""


def case_promote_applies_the_shipped_template_form():
    """UT-019: `— now:`/`— reason:`, exempt REQs, Test Delta rows; a gap writes nothing."""
    with tempfile.TemporaryDirectory() as tmp:
        spec_dir = Path(tmp) / ".sdlc" / "specs" / "auth"
        spec_dir.mkdir(parents=True)
        spec_file = spec_dir / "spec.md"
        spec_text = (
            "# Feature Spec: Auth\n\n**Feature Key:** AUTH\n\n## Requirements\n\n"
            "- `REQ-001` (AC-001): The system SHALL hash passwords.\n"
            "- `REQ-002` (AC-001): The system SHALL support MD5.\n\n## Test Plan\n\n"
            "| ID | Req | Test Name | Scenario |\n|----|-----|-----------|----|\n"
            "| UT-001 | REQ-001 | `case_hash` | x |\n| UT-002 | REQ-002 | `case_md5` | y |\n"
            "| IT-001 | REQ-001 | `case_login` | z |\n"
        )
        spec_file.write_text(spec_text, encoding="utf-8")
        delta = spec_dir / "quickfix-2026-12-20T00-00-00Z.md"
        delta.write_text(TEMPLATE_DELTA.replace("REQ-002`", "REQ-009`"), "utf-8")
        ok, message = promote_quickfix_delta(delta, today="2026-12-20")
        assert not ok and "REQ-009" in message, message
        assert spec_file.read_text(encoding="utf-8") == spec_text and delta.exists()
        delta.write_text(TEMPLATE_DELTA, encoding="utf-8")
        ok, message = promote_quickfix_delta(delta, today="2026-12-20")
        assert ok and "UT-001 (modified)" in message, message
        assert "2 added, 1 modified, 1 removed, 2 test rows" in message, message
        lines = spec_file.read_text(encoding="utf-8").splitlines()
        expected = [
            "- `REQ-001` (AC-001): The system SHALL hash passwords with Argon2id.",
            "- `REQ-002` (AC-001): REMOVED (2026-12-20) — insecure hash retired",
            "- `REQ-004` (AC-001): The system SHALL lock an account after 5 failures.",
            "",
            "## Requirements With No In-Code Verification",
            "",
            "- `REQ-005` (AC-002): The guide SHALL name the lockout period.",
        ]
        start = lines.index(expected[0])
        assert lines[start : start + len(expected)] == expected, lines
        rows = [line for line in lines if line.startswith("| UT-") or "| IT-" in line]
        assert rows[2] == "| UT-003 | REQ-004 | `case_lockout_after_five_failures` |  |"
        assert rows[4].startswith("| IT-002 | REQ-004, REQ-001 |"), rows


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
        assert "tampered" not in (
            root / ".sdlc" / "specs" / "demo" / "spec.md"
        ).read_text(encoding="utf-8")

        prev = os.environ.get(SDLC_DEPTH_ENV)
        os.environ[SDLC_DEPTH_ENV] = "1"
        try:
            blocked = run_implement_workflow(
                root, "demo", runner=runner, with_tests=False
            )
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


def case_deterministic_review_lists_every_gate_finding_and_names_the_verdict_rule():
    """The report counted '1 warnings' but its Findings table was empty."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _init_git_project(root, with_code=True)
        warned = run_review_workflow(
            root, "demo", deterministic_only=True, write_report=False
        )
        findings = _get_findings_section(warned.report_markdown)
        assert "`tests-missing`" in findings, warned.report_markdown
        assert warned.verdict == VERDICT_COMMENT
        rules = [rule["rule"] for rule in warned.to_dict()["verdict_rules"]]
        assert rules == ["gate-warnings", "not-independent-review"], rules
        assert "Rule `gate-warnings`" in warned.report_markdown

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _init_git_project(root)
        blocked = run_review_workflow(
            root, "demo", deterministic_only=True, with_tests=False, write_report=False
        )
        findings = _get_findings_section(blocked.report_markdown)
        assert "`trace-code`" in findings and "`trace-test`" in findings, findings
        assert blocked.verdict == VERDICT_REQUEST_CHANGES
        assert blocked.verdict_reasons[0][0] == "gate-errors", blocked.verdict_reasons


def _get_findings_section(markdown: str) -> str:
    """Return the text of the report's `## Findings` section."""
    return markdown.split("## Findings", 1)[1].split("## Verdict", 1)[0]


def case_review_fails_when_the_reviewer_edits_the_worktree():
    """A review is read-only; a reviewer that writes is a failed review."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _init_git_project(root, with_code=True)
        payload = json.dumps(
            {
                "checks": [{"name": "Correctness", "status": "PASS", "notes": "ok"}],
                "findings": [],
            }
        )

        def tamper(request, _):
            (request.working_dir / "app" / "core.py").write_text(
                "# tampered by the reviewer\n", encoding="utf-8"
            )
            return AgentResult(0, payload, "mock", "fresh-isolated-mock")

        result = run_review_workflow(
            root,
            "demo",
            runner=_ScriptedRunner(tamper),
            with_tests=False,
            write_report=False,
        )
        assert result.verdict == VERDICT_REQUEST_CHANGES, result.to_dict()
        assert any(
            item.get("name") == "Reviewer Isolation" and item.get("status") == "FAIL"
            for item in result.judgement_checks
        ), result.judgement_checks


def case_implement_preserves_uncommitted_sdlc_files_while_reverting_agent_edits():
    """Pre-existing uncommitted `.sdlc/` edits survive; only agent mutations are reverted."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _init_git_project(root, with_code=True)
        draft_note = root / ".sdlc" / "specs" / "demo" / "notes.md"
        draft_note.write_text("uncommitted user draft\n", encoding="utf-8")
        spec_path = root / ".sdlc" / "specs" / "demo" / "spec.md"
        updated_spec = (
            spec_path.read_text(encoding="utf-8") + "\n<!-- uncommitted edit -->\n"
        )
        spec_path.write_text(updated_spec, encoding="utf-8")

        def _act(req: AgentRequest, attempt: int) -> AgentResult:
            if attempt == 1:
                spec_path.write_text("agent tampered\n", encoding="utf-8")
                (root / ".sdlc" / "rogue.md").write_text(
                    "agent file\n", encoding="utf-8"
                )
            return AgentResult(0, "ok", "mock", "mock")

        result = run_implement_workflow(
            root, "demo", runner=_ScriptedRunner(_act), with_tests=False
        )
        assert result.exit_code == EXIT_CLEAN, result.to_dict()
        assert result.attempts == 2
        assert spec_path.read_text(encoding="utf-8") == updated_spec
        assert draft_note.read_text(encoding="utf-8") == "uncommitted user draft\n"
        assert not (root / ".sdlc" / "rogue.md").exists()


def case_diff_review_prompt_includes_untracked_files_and_fails_on_bad_ref():
    """Diff review includes untracked files in prompt and fails fast on invalid `--diff` ref."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "base.py").write_text(
            "def get_base():\n    return 1\n", encoding="utf-8"
        )
        subprocess.run(["git", "init", "-q"], cwd=str(root), check=True)
        subprocess.run(
            ["git", "config", "user.email", "test@example.com"],
            cwd=str(root),
            check=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "Test"], cwd=str(root), check=True
        )
        subprocess.run(["git", "add", "."], cwd=str(root), check=True)
        subprocess.run(["git", "commit", "-q", "-m", "seed"], cwd=str(root), check=True)

        (root / "new_feature.py").write_text(
            "def compute_total(amount):\n    return amount + 42\n", encoding="utf-8"
        )
        (root / "ignored_by_scope.py").write_text("SECRET = 99\n", encoding="utf-8")
        prompts = []

        def _record(req: AgentRequest, _attempt: int) -> AgentResult:
            prompts.append(req.prompt)
            return AgentResult(
                0,
                json.dumps(
                    {
                        "checks": [
                            {"name": "Correctness", "status": "PASS", "notes": "ok"}
                        ],
                        "findings": [],
                    }
                ),
                "mock",
                "fresh-isolated-mock",
            )

        scoped = run_review_workflow(
            root,
            runner=_ScriptedRunner(_record),
            with_tests=False,
            diff_ref="HEAD",
            only_paths=["new_feature.py"],
        )
        assert scoped.verdict == VERDICT_APPROVE, scoped.to_dict()
        assert len(prompts) == 1
        assert "+++ b/new_feature.py" in prompts[0], prompts[0]
        assert "+    return amount + 42" in prompts[0], prompts[0]
        assert "ignored_by_scope.py" not in prompts[0], prompts[0]

        prompts.clear()
        invalid = run_review_workflow(
            root,
            runner=_ScriptedRunner(_record),
            with_tests=False,
            diff_ref="does-not-exist",
        )
        assert invalid.verdict == VERDICT_REQUEST_CHANGES, invalid.to_dict()
        assert invalid.exit_code == EXIT_ERRORS, invalid.to_dict()
        assert prompts == [], "reviewer should not run for invalid diff ref"
        assert any(f.check == "diff-scope" for f in invalid.checks.findings)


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
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"], cwd=str(root), check=True
    )
    subprocess.run(["git", "config", "user.name", "Test"], cwd=str(root), check=True)
    subprocess.run(["git", "add", "."], cwd=str(root), check=True)
    subprocess.run(["git", "commit", "-q", "-m", "seed"], cwd=str(root), check=True)


if __name__ == "__main__":
    sys.exit(run_cases(globals()))

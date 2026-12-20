"""Deterministic implementation loop: `.sdlc/` guard, check gate, retry cap 2."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-008, CLI:NFR-001, SPECSTATUS:REQ-007, TAG:REQ-010

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from sdlc.agents.any_runner import (
    AgentRequest,
    AnyAgentRunner,
    is_recursion_blocked,
)
from sdlc.agents.cli_runner import create_agent_runner
from sdlc.artifacts.keys import create_feature_slug
from sdlc.checks.finding import CheckReport, EXIT_CLEAN, EXIT_ERRORS
from sdlc.checks.runner import run_checks
from sdlc.config.loader import load_engine_config
from sdlc.spec_status import STATUS_DRAFT
from sdlc.traceability import parse_spec, read_file_text

EXIT_BLOCKED = 3


@dataclass
class ImplementResult:
    slug: str
    exit_code: int
    attempts: int
    runner_name: str
    sdlc_violations: List[str] = field(default_factory=list)
    report: Optional[CheckReport] = None
    prompt: str = ""
    message: str = ""

    def to_dict(self) -> Dict[str, object]:
        return {
            "slug": self.slug,
            "exit_code": self.exit_code,
            "attempts": self.attempts,
            "runner": self.runner_name,
            "sdlc_violations": self.sdlc_violations,
            "message": self.message,
            "checks": self.report.to_dict(strict=True) if self.report else None,
        }


def run_implement_workflow(
    root: Path,
    raw_slug: str,
    runner: Optional[AnyAgentRunner] = None,
    runner_name: Optional[str] = None,
    plan_only: bool = False,
    allow_nested: bool = False,
    with_tests: bool = True,
) -> ImplementResult:
    """Run implementation in a bounded deterministic loop with `.sdlc/` write protection."""
    slug = create_feature_slug(raw_slug)
    refusal = _get_spec_refusal(root / ".sdlc" / "specs" / slug / "spec.md", slug)
    if refusal:
        return ImplementResult(
            slug=slug,
            exit_code=EXIT_ERRORS,
            attempts=0,
            runner_name="none",
            message=refusal,
        )
    engine_config, _ = load_engine_config(root)
    base_prompt = build_implement_prompt(root, slug, engine_config.docs_root)
    if plan_only or is_recursion_blocked(
        engine_config.agent.max_depth, allow_nested=allow_nested
    ):
        reason = (
            "plan-only requested"
            if plan_only
            else "nested agent invocation blocked by SDLC_DEPTH; pass --allow-nested to override"
        )
        return ImplementResult(
            slug=slug,
            exit_code=EXIT_CLEAN if plan_only else EXIT_BLOCKED,
            attempts=0,
            runner_name="none",
            prompt=base_prompt,
            message=reason,
        )
    active_runner = runner or create_agent_runner(
        runner_name or engine_config.agent.runner
    )
    return _run_implement_attempts(
        root,
        slug,
        base_prompt,
        active_runner,
        engine_config.agent.max_retries + 1,
        engine_config.agent.model,
        with_tests,
    )


def build_implement_prompt(root: Path, slug: str, docs_root: str) -> str:
    """Assemble the concise delegation prompt with inlined `.sdlc/rules.md`."""
    rules_path = root / ".sdlc" / "rules.md"
    rules_text = (
        rules_path.read_text(encoding="utf-8").strip()
        if rules_path.is_file()
        else "No rules file present."
    )
    return "\n".join(
        [
            'Implement feature "%s" following spec-driven development.' % slug,
            "",
            "READ FIRST:",
            "- .sdlc/specs/%s/spec.md" % slug,
            "- %s/tech.md and %s/architecture.md" % (docs_root, docs_root),
            "- .sdlc/requirements/entity-dictionary.md",
            "- .sdlc/CONVENTIONS.md § Code shape",
            "- .sdlc/ANNOTATION.md and .sdlc/config.json",
            "",
            "PROJECT RULES (.sdlc/rules.md — mandatory):",
            rules_text,
            "",
            "CONSTRAINTS:",
            "1. Do NOT modify anything under .sdlc/. Any edit under .sdlc/ is auto-reverted.",
            "2. Follow the spec's Code Layout, Test Plan, and CONVENTIONS § Code shape (public functions above private helpers; S-I-D + A/HC/LC names; no restating comments).",
            "3. Write each file's traceability header with `sdlc tag <file> <KEY:ID>...` (ranges like KEY:REQ-001..005 are fine), never by hand; .sdlc/ANNOTATION.md says what it refuses.",
            "4. Do NOT stealth-refactor unrelated files; list encountered weeds in your report.",
        ]
    )


def _run_implement_attempts(
    root: Path,
    slug: str,
    base_prompt: str,
    active_runner: AnyAgentRunner,
    max_attempts: int,
    model: Optional[str],
    with_tests: bool,
) -> ImplementResult:
    feedback = ""
    all_sdlc_violations: List[str] = []
    last_report: Optional[CheckReport] = None
    sdlc_snapshot = _read_sdlc_snapshot(root)
    for attempt in range(1, max_attempts + 1):
        prompt = _build_attempt_prompt(base_prompt, feedback)
        agent_result = active_runner.run(
            AgentRequest(
                prompt=prompt,
                working_dir=root,
                fresh_session=False,
                read_only=False,
                model=model,
                session_label="implement-%s" % slug,
            )
        )
        touched_sdlc = _revert_sdlc_changes(root, sdlc_snapshot)
        all_sdlc_violations.extend(touched_sdlc)
        last_report = run_checks(root, only_feature=slug, with_tests=with_tests)
        exit_code = last_report.get_exit_code(strict=True)
        if agent_result.is_ok() and not touched_sdlc and exit_code == EXIT_CLEAN:
            return ImplementResult(
                slug=slug,
                exit_code=EXIT_CLEAN,
                attempts=attempt,
                runner_name=active_runner.get_name(),
                sdlc_violations=all_sdlc_violations,
                report=last_report,
                message="Implementation passed all deterministic checks.",
            )
        feedback = _format_retry_feedback(
            agent_result.output, touched_sdlc, last_report
        )
    return ImplementResult(
        slug=slug,
        exit_code=EXIT_ERRORS,
        attempts=max_attempts,
        runner_name=active_runner.get_name(),
        sdlc_violations=all_sdlc_violations,
        report=last_report,
        message="Retry cap (%d attempts) reached with failing checks." % max_attempts,
    )


def _build_attempt_prompt(base_prompt: str, feedback: str) -> str:
    if not feedback:
        return base_prompt
    return base_prompt + "\n\nRETRY FAILURE CONTEXT:\n" + feedback


def _revert_sdlc_changes(
    root: Path, snapshot: Dict[str, Tuple[bool, bytes]]
) -> List[str]:
    """Revert only `.sdlc/` changes introduced since `snapshot` was taken."""
    current = _read_sdlc_snapshot(root)
    touched: List[str] = []
    for relative in sorted(set(current) - set(snapshot)):
        target = root / relative
        if target.is_symlink() or target.is_file():
            target.unlink()
            _clean_empty_parents(target.parent, root / ".sdlc")
        touched.append(relative)
    for relative, expected in sorted(snapshot.items()):
        if current.get(relative) == expected:
            continue
        _reset_sdlc_entry(root / relative, expected[0], expected[1])
        touched.append(relative)
    return sorted(touched)


def _read_sdlc_snapshot(root: Path) -> Dict[str, Tuple[bool, bytes]]:
    """Capture `(is_symlink, payload)` for every file or symlink under `.sdlc/`."""
    sdlc_dir = root / ".sdlc"
    if not sdlc_dir.is_dir():
        return {}
    snapshot: Dict[str, Tuple[bool, bytes]] = {}
    for directory, subdirectories, filenames in os.walk(str(sdlc_dir)):
        dir_path = Path(directory)
        for name in list(subdirectories):
            entry = dir_path / name
            if entry.is_symlink():
                relative = entry.relative_to(root).as_posix()
                snapshot[relative] = (True, os.readlink(str(entry)).encode("utf-8"))
                subdirectories.remove(name)
        for filename in filenames:
            entry = dir_path / filename
            relative = entry.relative_to(root).as_posix()
            if entry.is_symlink():
                snapshot[relative] = (True, os.readlink(str(entry)).encode("utf-8"))
            elif entry.is_file():
                snapshot[relative] = (False, entry.read_bytes())
    return snapshot


def _reset_sdlc_entry(target: Path, is_symlink: bool, payload: bytes) -> None:
    if target.is_symlink() or target.is_file():
        target.unlink()
    target.parent.mkdir(parents=True, exist_ok=True)
    if is_symlink:
        os.symlink(payload.decode("utf-8"), str(target))
    else:
        target.write_bytes(payload)


def _clean_empty_parents(directory: Path, stop_at: Path) -> None:
    current = directory
    while current != stop_at and stop_at in current.parents:
        try:
            current.rmdir()
        except OSError:
            break
        current = current.parent


def _format_retry_feedback(
    agent_output: str, touched_sdlc: List[str], report: CheckReport
) -> str:
    lines: List[str] = []
    if touched_sdlc:
        lines.append("UNAUTHORIZED .sdlc/ EDITS REVERTED: %s" % ", ".join(touched_sdlc))
    for gate in report.command_gates:
        if not gate.is_passing():
            lines.append(
                "FAILED GATE %s (%s): %s" % (gate.name, gate.command, gate.output[:400])
            )
    for finding in report.findings:
        if finding.severity in ("ERROR", "WARNING"):
            loc = " (%s)" % finding.location if finding.location else ""
            lines.append(
                "%s: %s — %s%s"
                % (finding.severity, finding.check, finding.message, loc)
            )
    if not lines and agent_output:
        lines.append(agent_output[:500])
    return "\n".join(lines)


def _get_spec_refusal(spec_path: Path, slug: str) -> str:
    """Return why the spec cannot be implemented (absent, or a draft), else ''."""
    if not spec_path.is_file():
        return "Spec not found at .sdlc/specs/%s/spec.md" % slug
    spec = parse_spec(read_file_text(str(spec_path)) or "")
    if spec["status"] != STATUS_DRAFT:
        return ""
    return (
        "Spec '%s' is a draft. Review it, then change its '**Status:**' line "
        "in .sdlc/specs/%s/spec.md to 'approved' and run again." % (slug, slug)
    )

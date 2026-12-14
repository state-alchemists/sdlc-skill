"""Deterministic review orchestrator: verification first, fresh reviewer, Python verdict."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-009, CLI:NFR-001

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from sdlc.agents.any_runner import AgentRequest, AnyAgentRunner
from sdlc.agents.cli_runner import create_agent_runner
from sdlc.artifacts.keys import create_feature_slug
from sdlc.checks.finding import CheckReport, EXIT_CLEAN, EXIT_ERRORS, EXIT_WARNINGS
from sdlc.checks.runner import run_checks
from sdlc.config.loader import load_engine_config
from sdlc.traceability.spec_parse import get_spec_paths_by_slug
from sdlc.workflow.isolation import check_review_isolation, get_worktree_fingerprint
from sdlc.workflow.review_prompt import (
    build_review_prompt,
    parse_reviewer_json,
    render_review_report_markdown,
    write_review_report_file,
)

VERDICT_APPROVE = "APPROVE"
VERDICT_COMMENT = "COMMENT"
VERDICT_REQUEST_CHANGES = "REQUEST CHANGES"


@dataclass
class ReviewResult:
    slug: str
    verdict: str
    provenance: str
    report_path: str
    exit_code: int
    checks: CheckReport
    mode: str = "spec"
    report_markdown: str = ""
    judgement_checks: List[Dict[str, str]] = field(default_factory=list)
    judgement_findings: List[Dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "slug": self.slug,
            "mode": self.mode,
            "verdict": self.verdict,
            "provenance": self.provenance,
            "report_path": self.report_path,
            "exit_code": self.exit_code,
            "checks": self.checks.to_dict(strict=True),
            "judgement_checks": self.judgement_checks,
            "judgement_findings": self.judgement_findings,
        }


def run_review_workflow(
    root: Path,
    raw_slug: Optional[str] = None,
    runner: Optional[AnyAgentRunner] = None,
    runner_name: Optional[str] = None,
    deterministic_only: bool = False,
    with_tests: bool = True,
    write_report: Optional[bool] = None,
    diff_ref: Optional[str] = None,
    only_paths: Optional[Sequence[str]] = None,
) -> ReviewResult:
    """Run deterministic gates, invoke an isolated reviewer, and map verdict in Python."""
    root = Path(root)
    mode, slug, effective_diff, unknown_error = _resolve_review_mode(
        root, raw_slug, diff_ref, only_paths
    )
    if unknown_error is not None:
        return _build_unknown_feature_result(slug or str(raw_slug), unknown_error)
    engine_config, _ = load_engine_config(root)
    report = run_checks(
        root,
        only_feature=slug if mode == "spec" else None,
        with_tests=with_tests,
        diff_ref=effective_diff if mode == "diff" else None,
        only_paths=only_paths if mode == "diff" else None,
    )
    if any(finding.check == "diff-scope" for finding in report.findings):
        return _build_review_result(
            root,
            mode,
            slug,
            effective_diff,
            "invalid-diff-scope",
            report,
            [],
            [],
            False,
        )
    fingerprint = None if deterministic_only else get_worktree_fingerprint(root)
    judgement_checks, judgement_findings, provenance = _collect_judgement(
        root,
        slug if mode == "spec" else None,
        engine_config,
        report,
        runner,
        runner_name,
        deterministic_only,
        effective_diff if mode == "diff" else None,
        only_paths if mode == "diff" else None,
    )
    if not deterministic_only:
        judgement_checks, provenance = check_review_isolation(
            root, fingerprint, judgement_checks, provenance
        )
    return _build_review_result(
        root,
        mode,
        slug,
        effective_diff,
        provenance,
        report,
        judgement_checks,
        judgement_findings,
        write_report,
    )


def compute_review_verdict(
    report: CheckReport,
    judgement_checks: List[Dict[str, str]],
    provenance: str,
) -> str:
    """Deterministically map deterministic + judgement outcomes to a review verdict."""
    counts = report.get_counts()
    failed_gate = any(not gate.is_passing() for gate in report.command_gates)
    has_fail = any(
        str(item.get("status", "")).upper() == "FAIL" for item in judgement_checks
    )
    if counts["errors"] > 0 or failed_gate or has_fail:
        return VERDICT_REQUEST_CHANGES
    has_partial = any(
        str(item.get("status", "")).upper() != "PASS" for item in judgement_checks
    )
    is_independent = provenance.startswith("fresh-isolated")
    if (
        counts["warnings"] > 0
        or has_partial
        or not judgement_checks
        or not is_independent
    ):
        return VERDICT_COMMENT
    return VERDICT_APPROVE


def _build_review_result(
    root: Path,
    mode: str,
    slug: Optional[str],
    effective_diff: Optional[str],
    provenance: str,
    report: CheckReport,
    judgement_checks: List[Dict[str, str]],
    judgement_findings: List[Dict[str, str]],
    write_report: Optional[bool],
) -> ReviewResult:
    verdict = compute_review_verdict(report, judgement_checks, provenance)
    target_label = slug or (effective_diff or "changes")
    markdown = render_review_report_markdown(
        target_label,
        provenance,
        verdict,
        report,
        judgement_checks,
        judgement_findings,
        mode=mode,
    )
    should_write = _should_write_report(root, mode, write_report)
    report_rel = (
        write_review_report_file(root, slug or "diff", markdown) if should_write else ""
    )
    return ReviewResult(
        slug=target_label,
        mode=mode,
        verdict=verdict,
        provenance=provenance,
        report_path=report_rel,
        report_markdown=markdown,
        exit_code=_map_verdict_to_exit_code(verdict),
        checks=report,
        judgement_checks=judgement_checks,
        judgement_findings=judgement_findings,
    )


def _build_unknown_feature_result(slug: str, error_message: str) -> ReviewResult:
    report = CheckReport()
    report.add_error("unknown-feature", error_message, ".sdlc/specs/")
    markdown = render_review_report_markdown(
        slug, "invalid-feature", VERDICT_REQUEST_CHANGES, report, [], [], mode="spec"
    )
    return ReviewResult(
        slug=slug,
        mode="spec",
        verdict=VERDICT_REQUEST_CHANGES,
        provenance="invalid-feature",
        report_path="",
        report_markdown=markdown,
        exit_code=EXIT_ERRORS,
        checks=report,
    )


def _resolve_review_mode(
    root: Path,
    raw_slug: Optional[str],
    diff_ref: Optional[str],
    only_paths: Optional[Sequence[str]],
) -> Tuple[str, Optional[str], Optional[str], Optional[str]]:
    specs = get_spec_paths_by_slug(str(root))
    git_default = "HEAD" if (root / ".git").exists() else None
    if raw_slug and not diff_ref and not only_paths:
        slug = create_feature_slug(raw_slug)
        if slug in specs:
            return "spec", slug, None, None
        if specs:
            known = ", ".join(sorted(specs))
            return (
                "spec",
                slug,
                None,
                "No spec found for feature '%s' (known features: %s)." % (slug, known),
            )
        return "diff", slug, git_default, None
    effective_diff = (
        diff_ref if diff_ref is not None else (None if only_paths else git_default)
    )
    return "diff", None, effective_diff, None


def _should_write_report(root: Path, mode: str, write_report: Optional[bool]) -> bool:
    if write_report is not None:
        return write_report
    if mode == "spec":
        return True
    return (root / ".sdlc" / "reviews").is_dir()


def _collect_judgement(
    root: Path,
    slug: Optional[str],
    engine_config: Any,
    report: CheckReport,
    runner: Optional[AnyAgentRunner],
    runner_name: Optional[str],
    deterministic_only: bool,
    diff_ref: Optional[str],
    only_paths: Optional[Sequence[str]],
) -> Tuple[List[Dict[str, str]], List[Dict[str, str]], str]:
    """Return `(checks, findings, provenance)` from a fresh isolated reviewer."""
    if deterministic_only:
        return [], [], "deterministic-only"
    active_runner = runner or create_agent_runner(
        runner_name or engine_config.agent.runner
    )
    prompt = build_review_prompt(
        root,
        slug,
        engine_config.docs_root,
        report,
        diff_ref=diff_ref,
        only_paths=only_paths,
    )
    agent_result = active_runner.run(
        AgentRequest(
            prompt=prompt,
            working_dir=root,
            fresh_session=True,
            read_only=True,
            model=engine_config.agent.model,
            session_label="review-%s" % (slug or "diff"),
        )
    )
    parsed = parse_reviewer_json(agent_result.output)
    checks, findings = parsed["checks"], parsed["findings"]
    if not agent_result.is_ok() and not checks:
        checks = [
            {
                "name": "Reviewer Execution",
                "status": "PARTIAL",
                "notes": agent_result.output[:300]
                or "Reviewer returned non-zero exit.",
            }
        ]
    return checks, findings, agent_result.provenance


def _map_verdict_to_exit_code(verdict: str) -> int:
    if verdict == VERDICT_APPROVE:
        return EXIT_CLEAN
    if verdict == VERDICT_COMMENT:
        return EXIT_WARNINGS
    return EXIT_ERRORS

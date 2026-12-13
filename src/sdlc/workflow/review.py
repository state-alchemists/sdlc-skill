"""Deterministic review orchestrator: verification first, fresh reviewer, Python verdict."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-009, CLI:NFR-001

from __future__ import annotations

import datetime
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sdlc.agents.any_runner import AgentRequest, AnyAgentRunner
from sdlc.agents.cli_runner import create_agent_runner
from sdlc.artifacts.keys import create_feature_slug
from sdlc.checks.finding import CheckReport, EXIT_CLEAN, EXIT_ERRORS, EXIT_WARNINGS
from sdlc.checks.runner import run_checks
from sdlc.config.loader import load_engine_config
from sdlc.workflow.isolation import (
    check_review_isolation,
    get_worktree_fingerprint,
)

VERDICT_APPROVE = "APPROVE"
VERDICT_COMMENT = "COMMENT"
VERDICT_REQUEST_CHANGES = "REQUEST CHANGES"
JSON_FENCE_PATTERN = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)


@dataclass
class ReviewResult:
    slug: str
    verdict: str
    provenance: str
    report_path: str
    exit_code: int
    checks: CheckReport
    judgement_checks: List[Dict[str, str]] = field(default_factory=list)
    judgement_findings: List[Dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "slug": self.slug,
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
    raw_slug: str,
    runner: Optional[AnyAgentRunner] = None,
    runner_name: Optional[str] = None,
    deterministic_only: bool = False,
    with_tests: bool = True,
    write_report: bool = True,
) -> ReviewResult:
    """Run deterministic gates, invoke an isolated reviewer, and map verdict in Python."""
    slug = create_feature_slug(raw_slug)
    engine_config, _ = load_engine_config(root)
    report = run_checks(root, only_feature=slug, with_tests=with_tests)
    fingerprint = None if deterministic_only else get_worktree_fingerprint(root)
    judgement_checks, judgement_findings, provenance = _collect_judgement(
        root, slug, engine_config, report, runner, runner_name, deterministic_only
    )
    if not deterministic_only:
        judgement_checks, provenance = check_review_isolation(
            root, fingerprint, judgement_checks, provenance
        )
    verdict = compute_review_verdict(report, judgement_checks, provenance)
    report_rel = ""
    if write_report:
        report_rel = _write_review_report(
            root,
            slug,
            verdict,
            provenance,
            report,
            judgement_checks,
            judgement_findings,
        )
    exit_code = _map_verdict_to_exit_code(verdict)
    return ReviewResult(
        slug=slug,
        verdict=verdict,
        provenance=provenance,
        report_path=report_rel,
        exit_code=exit_code,
        checks=report,
        judgement_checks=judgement_checks,
        judgement_findings=judgement_findings,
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


def build_review_prompt(
    root: Path, slug: str, docs_root: str, report: CheckReport
) -> str:
    """Build the isolated review prompt carrying pre-executed verification evidence."""
    rules_path = root / ".sdlc" / "rules.md"
    rules_text = (
        rules_path.read_text(encoding="utf-8").strip()
        if rules_path.is_file()
        else "No rules file present."
    )
    evidence_json = json.dumps(report.to_dict(strict=True), indent=2)
    return "\n".join(
        [
            'Review feature "%s" against its spec. You are read-only.' % slug,
            "READ: .sdlc/specs/%s/spec.md, %s/architecture.md, .sdlc/CONVENTIONS.md § Code shape"
            % (slug, docs_root),
            "",
            "PROJECT RULES (.sdlc/rules.md):",
            rules_text,
            "",
            "DETERMINISTIC VERIFICATION EVIDENCE (already executed):",
            evidence_json,
            "",
            'Return ONLY a JSON object: {"checks": [{"name": "...", "status": "PASS|FAIL|PARTIAL", "notes": "file:line evidence"}], "findings": [{"severity": "HIGH|MEDIUM|LOW", "file": "...", "issue": "...", "consequence": "...", "how_to_detect": "...", "gate_candidate": "linter/checker or none"}]}',
            "Cover: Correctness, Entity Fidelity, ADR Compliance, Rules Compliance, Test Coverage, Code Shape (S-I-D + A/HC/LC naming, public-above-private, no restating comments).",
        ]
    )


def parse_reviewer_json(output: str) -> Dict[str, List[Dict[str, str]]]:
    """Extract structured checks and findings JSON from reviewer output."""
    text = output.strip()
    if not text:
        return {"checks": [], "findings": []}
    candidates = [text]
    fenced = JSON_FENCE_PATTERN.search(text)
    if fenced:
        candidates.insert(0, fenced.group(1))
    for candidate in candidates:
        try:
            data = json.loads(candidate)
        except ValueError:
            continue
        if isinstance(data, dict):
            checks = data.get("checks", [])
            findings = data.get("findings", [])
            return {
                "checks": [c for c in checks if isinstance(c, dict)],
                "findings": [f for f in findings if isinstance(f, dict)],
            }
    return {"checks": [], "findings": []}


def _collect_judgement(
    root: Path,
    slug: str,
    engine_config: Any,
    report: CheckReport,
    runner: Optional[AnyAgentRunner],
    runner_name: Optional[str],
    deterministic_only: bool,
) -> Tuple[List[Dict[str, str]], List[Dict[str, str]], str]:
    """Return `(checks, findings, provenance)` from a fresh isolated reviewer."""
    if deterministic_only:
        return [], [], "deterministic-only"
    active_runner = runner or create_agent_runner(
        runner_name or engine_config.agent.runner
    )
    agent_result = active_runner.run(
        AgentRequest(
            prompt=build_review_prompt(root, slug, engine_config.docs_root, report),
            working_dir=root,
            fresh_session=True,
            read_only=True,
            model=engine_config.agent.model,
            session_label="review-%s" % slug,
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


def _write_review_report(
    root: Path,
    slug: str,
    verdict: str,
    provenance: str,
    report: CheckReport,
    judgement_checks: List[Dict[str, str]],
    judgement_findings: List[Dict[str, str]],
) -> str:
    timestamp = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H-%M-%SZ")
    report_dir = root / ".sdlc" / "reviews" / slug
    report_dir.mkdir(parents=True, exist_ok=True)
    lines = ["# Review Report: %s" % slug, ""]
    lines.extend(_render_evidence(slug, provenance, report))
    lines.extend(_render_compliance(judgement_checks))
    lines.extend(_render_findings(judgement_findings))
    lines.extend(["", "## Verdict", "- **%s**" % verdict, ""])
    (report_dir / ("report-%s.md" % timestamp)).write_text(
        "\n".join(lines), encoding="utf-8"
    )
    return ".sdlc/reviews/%s/report-%s.md" % (slug, timestamp)


def _render_evidence(slug: str, provenance: str, report: CheckReport) -> List[str]:
    counts = report.get_counts()
    lines = [
        "## Review Context",
        "Provenance: `%s`. Verdict computed deterministically in Python." % provenance,
        "",
        "## Verification Evidence",
        "| Gate | Command | Result |",
        "|------|---------|--------|",
        "| Deterministic checks | `sdlc check --feature %s --strict` | %d errors, %d warnings, %d info |"
        % (slug, counts["errors"], counts["warnings"], counts["info"]),
    ]
    for gate in report.command_gates:
        status = "PASS" if gate.is_passing() else "FAIL (exit %d)" % gate.exit_code
        lines.append("| %s | `%s` | %s |" % (gate.name, gate.command, status))
    return lines


def _render_compliance(judgement_checks: List[Dict[str, str]]) -> List[str]:
    lines = [
        "",
        "## Spec Compliance",
        "| Check | Status | Notes |",
        "|-------|--------|-------|",
    ]
    for item in judgement_checks:
        lines.append(
            "| %s | %s | %s |"
            % (
                item.get("name", "Check"),
                item.get("status", "PARTIAL"),
                item.get("notes", ""),
            )
        )
    return lines


def _render_findings(judgement_findings: List[Dict[str, str]]) -> List[str]:
    lines = [
        "",
        "## Findings",
        "| Severity | File | Issue | If you merge this | How you would find out | Gate candidate |",
        "|----------|------|-------|-------------------|------------------------|----------------|",
    ]
    for item in judgement_findings:
        lines.append(
            "| %s | %s | %s | %s | %s | %s |"
            % (
                item.get("severity", "MEDIUM"),
                item.get("file", ""),
                item.get("issue", ""),
                item.get("consequence", ""),
                item.get("how_to_detect", ""),
                item.get("gate_candidate", "none"),
            )
        )
    return lines


def _map_verdict_to_exit_code(verdict: str) -> int:
    if verdict == VERDICT_APPROVE:
        return EXIT_CLEAN
    if verdict == VERDICT_COMMENT:
        return EXIT_WARNINGS
    return EXIT_ERRORS

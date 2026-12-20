"""Rendering a review report: evidence, reviewer checks, every finding, the verdict."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-009, CLI:NFR-001, FIX:REQ-009

from __future__ import annotations

import datetime
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

from sdlc.checks.finding import CheckReport, ERROR, INFO

NO_LOCATION = "(whole project)"


def render_review_report_markdown(
    target_label: str,
    provenance: str,
    verdict: str,
    report: CheckReport,
    judgement_checks: List[Dict[str, str]],
    judgement_findings: List[Dict[str, str]],
    mode: str = "spec",
    verdict_reasons: Sequence[Tuple[str, str]] = (),
) -> str:
    """Render a structured Markdown review report carrying verification evidence."""
    lines = ["# Review Report: %s" % target_label, ""]
    lines.extend(_render_evidence(target_label, provenance, report, mode))
    lines.extend(_render_compliance(judgement_checks, mode))
    lines.extend(_render_findings(report, judgement_findings))
    lines.extend(["", "## Verdict", "- **%s**" % verdict])
    lines.extend("- Rule `%s`: %s" % (rule, why) for rule, why in verdict_reasons)
    lines.append("")
    return "\n".join(lines)


def write_review_report_file(root: Path, slug: str, markdown: str) -> str:
    """Write `.sdlc/reviews/<slug>/report-<ts>.md` and return its repo-relative path."""
    timestamp = datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H-%M-%SZ"
    )
    report_dir = root / ".sdlc" / "reviews" / slug
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / ("report-%s.md" % timestamp)).write_text(markdown, encoding="utf-8")
    return ".sdlc/reviews/%s/report-%s.md" % (slug, timestamp)


def _render_evidence(
    target_label: str, provenance: str, report: CheckReport, mode: str
) -> List[str]:
    counts = report.get_counts()
    cmd = (
        "sdlc check --feature %s --strict" % target_label
        if mode == "spec"
        else "sdlc check --strict"
    )
    lines = [
        "## Review Context",
        "Mode: `%s`. Provenance: `%s`. Verdict computed deterministically in Python."
        % (mode, provenance),
        "",
        "## Verification Evidence",
        "| Gate | Command | Result |",
        "|------|---------|--------|",
        "| Deterministic checks | `%s` | %d errors, %d warnings, %d info |"
        % (cmd, counts["errors"], counts["warnings"], counts["info"]),
    ]
    for gate in report.command_gates:
        status = "PASS" if gate.is_passing() else "FAIL (exit %d)" % gate.exit_code
        lines.append("| %s | `%s` | %s |" % (gate.name, gate.command, status))
    return lines


def _render_compliance(judgement_checks: List[Dict[str, str]], mode: str) -> List[str]:
    heading = "## Spec Compliance" if mode == "spec" else "## Review Checks"
    lines = ["", heading, "| Check | Status | Notes |", "|-------|--------|-------|"]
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


def _render_findings(
    report: CheckReport, judgement_findings: List[Dict[str, str]]
) -> List[str]:
    """Every gate finding first (they set the verdict), then the reviewer's own."""
    lines = [
        "",
        "## Findings",
        "| Severity | File | Issue | If you merge this | How you would find out | Gate candidate |",
        "|----------|------|-------|-------------------|------------------------|----------------|",
    ]
    for row in _get_gate_rows(report):
        lines.append("| %s |" % " | ".join(_format_cell(cell) for cell in row))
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


def _get_gate_rows(report: CheckReport) -> List[Tuple[str, ...]]:
    """One row per ERROR/WARNING finding and failed command gate; INFO grouped."""
    rows: List[Tuple[str, ...]] = []
    for gate in report.command_gates:
        if not gate.is_passing():
            rows.append(
                (
                    ERROR,
                    NO_LOCATION,
                    "`%s` failed with exit %d: `%s`"
                    % (gate.name, gate.exit_code, gate.command),
                    "`sdlc check` exits 2; the verdict is REQUEST CHANGES",
                    "Run `%s`" % gate.command,
                    "already a gate: `%s`" % gate.name,
                )
            )
    info_counts: Dict[str, int] = {}
    for finding in report.findings:
        if finding.severity == INFO:
            info_counts[finding.check] = info_counts.get(finding.check, 0) + 1
            continue
        rows.append(
            (
                finding.severity,
                finding.location or NO_LOCATION,
                _format_issue(finding),
                (
                    "`sdlc check` exits 2; the verdict is REQUEST CHANGES"
                    if finding.severity == ERROR
                    else "`sdlc check --strict` exits 1; the verdict cannot be APPROVE"
                ),
                "`sdlc check --strict` reports it",
                "already a gate: `%s`" % finding.check,
            )
        )
    for check, count in sorted(info_counts.items()):
        rows.append(
            (
                INFO,
                NO_LOCATION,
                "`%s` — %d informational finding(s)" % (check, count),
                "Nothing fails",
                "`sdlc check --verbose` lists them",
                "already a gate: `%s`" % check,
            )
        )
    return rows


def _format_issue(finding) -> str:
    """The Issue cell: the check, its message, and the fix when it has one."""
    issue = "`%s` — %s" % (finding.check, finding.message)
    return "%s Fix: %s" % (issue, finding.fix) if finding.fix else issue


def _format_cell(text: str) -> str:
    """Keep a table cell on one line: a pipe or newline would break the row."""
    return " ".join(str(text).split()).replace("|", "\\|")

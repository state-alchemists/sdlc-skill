"""Human-readable text and machine-readable JSON formatters."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-010, CLI:NFR-001, FIX:REQ-002

from __future__ import annotations

import json
from typing import Any, Dict, List

from sdlc.checks.finding import CheckReport, ERROR, INFO, WARNING

SEVERITY_ORDER = {ERROR: 0, WARNING: 1, INFO: 2}


def format_check_report_text(report: CheckReport, verbose: bool = False) -> str:
    """Render a CheckReport in deterministic severity-sorted human text.

    Repeated INFO findings are grouped by check unless `verbose` is set; the
    JSON payload always carries every finding.
    """
    lines: List[str] = []
    for gate in report.command_gates:
        status = "PASS" if gate.is_passing() else "FAIL (exit %d)" % gate.exit_code
        lines.append("GATE %s: %s — %s" % (gate.name, status, gate.command))
    ordered = sorted(
        report.findings,
        key=lambda item: (
            SEVERITY_ORDER.get(item.severity, 9),
            item.check,
            item.location,
            item.message,
        ),
    )
    lines.extend(_format_findings(ordered, verbose))
    counts = report.get_counts()
    if lines:
        lines.append("")
    lines.append(
        "%d errors, %d warnings, %d info"
        % (counts["errors"], counts["warnings"], counts["info"])
    )
    return "\n".join(lines)


def format_json_payload(payload: Dict[str, Any]) -> str:
    """Serialize any structured command payload as canonical indented JSON."""
    return json.dumps(payload, indent=2)


def _format_findings(findings, verbose: bool) -> List[str]:
    """Render findings, grouping repeated INFO checks unless verbose."""
    lines: List[str] = []
    info_groups: Dict[str, List[Any]] = {}
    for finding in findings:
        if finding.severity == INFO:
            info_groups.setdefault(finding.check, []).append(finding)
            continue
        lines.append(_format_finding(finding))
    for check, items in info_groups.items():
        if verbose or len(items) == 1:
            lines.extend(_format_finding(item) for item in items)
        else:
            lines.append(
                "INFO: %s — %d findings; run with --verbose or --json for detail."
                % (check, len(items))
            )
    return lines


def _format_finding(finding) -> str:
    """Render one finding as `<SEVERITY>: <check> — <message> (<location>)`."""
    suffix = " (%s)" % finding.location if finding.location else ""
    line = "%s: %s — %s%s" % (
        finding.severity,
        finding.check,
        finding.message,
        suffix,
    )
    return line + ("\n  fix: %s" % finding.fix if finding.fix else "")

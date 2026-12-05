"""Human-readable text and machine-readable JSON formatters."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-010, CLI:NFR-001

from __future__ import annotations

import json
from typing import Any, Dict, List

from sdlc.checks.finding import CheckReport, ERROR, INFO, WARNING

SEVERITY_ORDER = {ERROR: 0, WARNING: 1, INFO: 2}


def format_check_report_text(report: CheckReport) -> str:
    """Render a CheckReport in deterministic severity-sorted human text."""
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
    for finding in ordered:
        suffix = " (%s)" % finding.location if finding.location else ""
        lines.append("%s: %s — %s%s" % (finding.severity, finding.check, finding.message, suffix))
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

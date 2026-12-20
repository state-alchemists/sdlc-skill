"""Emitting a shape finding at the configured severity."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002

from __future__ import annotations

from sdlc.checks.finding import CheckReport, ERROR, INFO


def emit(
    report: CheckReport, severity: str, check: str, message: str, location: str
) -> None:
    """Report `message` as an error or info when severity says so, else a warning."""
    if severity == ERROR:
        report.add_error(check, message, location)
    elif severity == INFO:
        report.add_info(check, message, location)
    else:
        report.add_warning(check, message, location)

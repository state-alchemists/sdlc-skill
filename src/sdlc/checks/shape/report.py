"""Emitting a shape finding at the configured severity."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002, FIX:REQ-008

from __future__ import annotations

from sdlc.checks.finding import CheckReport, ERROR, INFO


def emit(
    report: CheckReport,
    severity: str,
    check: str,
    message: str,
    location: str,
    fix: str = "",
) -> None:
    """Report `message` as an error or info when severity says so, else a warning."""
    if severity == ERROR:
        report.add_error(check, message, location, fix)
    elif severity == INFO:
        report.add_info(check, message, location, fix)
    else:
        report.add_warning(check, message, location, fix)


def get_allow_fix(section: str, path: str, remedy: str) -> str:
    """Build a fix: the remedy, or an `opinions.<section>.allow` entry with a reason."""
    return (
        '%s, or add "%s" to opinions.%s.allow in .sdlc/config.json with the reason'
        % (remedy, path, section)
    )

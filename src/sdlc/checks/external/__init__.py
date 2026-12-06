"""First-class optional external gates (`semgrep` and `lizard`)."""

# SPEC: .sdlc/specs/external-gates/spec.md
# IMPLEMENTS: EXTGATE:REQ-002, EXTGATE:REQ-004, EXTGATE:NFR-001

from sdlc.checks.external.lizard import (
    build_lizard_command,
    parse_lizard_warnings,
    run_lizard_gate,
)
from sdlc.checks.external.runner import run_external_gates
from sdlc.checks.external.semgrep import parse_semgrep_json, run_semgrep_gate

__all__ = [
    "build_lizard_command",
    "parse_lizard_warnings",
    "parse_semgrep_json",
    "run_external_gates",
    "run_lizard_gate",
    "run_semgrep_gate",
]

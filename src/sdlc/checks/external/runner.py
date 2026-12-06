"""Unified external-gate runner coordinating optional Semgrep and Lizard checks."""

# SPEC: .sdlc/specs/external-gates/spec.md
# IMPLEMENTS: EXTGATE:REQ-002, EXTGATE:REQ-004, EXTGATE:NFR-001

from __future__ import annotations

from pathlib import Path
from typing import Callable, List, Optional, Set, Tuple

from sdlc.checks.external.lizard import run_lizard_gate
from sdlc.checks.external.semgrep import run_semgrep_gate
from sdlc.checks.finding import CheckReport
from sdlc.checks.traceability import TraceabilityContext
from sdlc.config.schema import EngineConfig
from sdlc.traceability.base import SKIPPED_DIRECTORIES

CommandRunner = Callable[[List[str], Path], Tuple[int, str, str]]


def run_external_gates(
    root: Path,
    engine_config: EngineConfig,
    context: Optional[TraceabilityContext],
    report: CheckReport,
    command_runner: Optional[CommandRunner] = None,
    program_finder: Optional[Callable[[str], Optional[str]]] = None,
) -> None:
    """Execute active optional external gates (`semgrep`, `lizard`) over `root`."""
    gates = engine_config.gates
    skip_directories = _resolve_skip_directories(context)
    run_semgrep_gate(
        root,
        gates.semgrep,
        report,
        command_runner=command_runner,
        program_finder=program_finder,
    )
    run_lizard_gate(
        root,
        gates.lizard,
        skip_directories,
        report,
        command_runner=command_runner,
        program_finder=program_finder,
    )


def _resolve_skip_directories(context: Optional[TraceabilityContext]) -> Set[str]:
    if context is None or not context.validator_config:
        return set(SKIPPED_DIRECTORIES)
    scan = context.validator_config.get("scan", {})
    skipped = set(scan.get("skip_directories", SKIPPED_DIRECTORIES))
    included = set(scan.get("scan_directories", ()))
    return skipped - included

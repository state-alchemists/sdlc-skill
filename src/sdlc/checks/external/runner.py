"""Unified external-gate runner coordinating Semgrep, Lizard, and standalone PLANT checkers."""

# SPEC: .sdlc/specs/external-gates/spec.md
# IMPLEMENTS: EXTGATE:REQ-002, EXTGATE:REQ-004, EXTGATE:NFR-001

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Callable, List, Optional, Set, Tuple

from sdlc.checks.external.lizard import run_lizard_gate
from sdlc.checks.external.semgrep import run_semgrep_gate
from sdlc.checks.finding import CheckReport, CommandGateResult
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
    scope_files: Optional[Set[str]] = None,
) -> None:
    """Execute active optional external gates (`semgrep`, `lizard`, `checkers`) over `root`."""
    gates = engine_config.gates
    skip_directories = _resolve_skip_directories(context)
    run_semgrep_gate(
        root,
        gates.semgrep,
        report,
        command_runner=command_runner,
        program_finder=program_finder,
        scope_files=scope_files,
    )
    run_lizard_gate(
        root,
        gates.lizard,
        skip_directories,
        report,
        command_runner=command_runner,
        program_finder=program_finder,
        allow=engine_config.opinions.complexity.allow,
        scope_files=scope_files,
    )
    if gates.checkers and scope_files is None:
        _run_custom_checkers(
            root, gates.checkers, report, command_runner=command_runner
        )


def _run_custom_checkers(
    root: Path,
    checkers: Tuple[str, ...],
    report: CheckReport,
    command_runner: Optional[CommandRunner] = None,
) -> None:
    """Run standalone PLANT-tested checkers listed in `gates.checkers` (plain + `--self-test`)."""
    runner = command_runner or _run_python_script
    for rel in checkers:
        script = Path(root) / rel
        if not script.is_file():
            report.add_error(
                "custom-checker",
                "Listed checker '%s' is missing from disk." % rel,
                rel,
            )
            continue
        for label, extra in ((rel, []), ("%s --self-test" % rel, ["--self-test"])):
            code, stdout, stderr = runner(
                [sys.executable, str(script)] + extra, Path(root)
            )
            output = (stdout + "\n" + stderr).strip()
            report.add_command_gate(
                CommandGateResult(
                    name="checker:%s" % label,
                    command="python3 %s%s" % (rel, " --self-test" if extra else ""),
                    exit_code=code,
                    output=output[:600],
                )
            )
            if code != 0:
                report.add_error(
                    "custom-checker",
                    "Checker '%s' exited %d." % (label, code),
                    rel,
                )


def _run_python_script(command: List[str], root: Path) -> Tuple[int, str, str]:
    completed = subprocess.run(command, cwd=str(root), capture_output=True, text=True)
    return completed.returncode, completed.stdout or "", completed.stderr or ""


def _resolve_skip_directories(context: Optional[TraceabilityContext]) -> Set[str]:
    if context is None or not context.validator_config:
        return set(SKIPPED_DIRECTORIES)
    scan = context.validator_config.get("scan", {})
    skipped = set(scan.get("skip_directories", SKIPPED_DIRECTORIES))
    included = set(scan.get("scan_directories", ()))
    return skipped - included

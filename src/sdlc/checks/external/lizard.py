"""Optional Lizard gate: polyglot cyclomatic complexity, NLOC, and argument caps."""

# SPEC: .sdlc/specs/external-gates/spec.md
# IMPLEMENTS: EXTGATE:REQ-004, EXTGATE:REQ-005, EXTGATE:NFR-001

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from typing import Callable, Iterable, List, Optional, Set, Tuple

from sdlc.checks.finding import CheckReport, CommandGateResult, ERROR, WARNING
from sdlc.checks.shape.exempt import find_shape_exemption
from sdlc.config.loader import CONFIG_RELATIVE_PATH
from sdlc.config.schema.gates import LizardGateConfig
from sdlc.config.tooling import get_install_hint

LIZARD_WARNING_PATTERN = re.compile(
    r"^(?P<path>.+?):(?P<line>\d+):\s*warning:\s*(?P<message>.+)$"
)
CommandRunner = Callable[[List[str], Path], Tuple[int, str, str]]


def run_lizard_gate(
    root: Path,
    config: LizardGateConfig,
    skip_directories: Iterable[str],
    report: CheckReport,
    command_runner: Optional[CommandRunner] = None,
    program_finder: Optional[Callable[[str], Optional[str]]] = None,
    allow: Optional[dict] = None,
    scope_files: Optional[Set[str]] = None,
) -> None:
    """Run Lizard over `root` (or `scope_files`) when `gates.lizard.enabled` is true."""
    if not config.enabled or (scope_files is not None and not scope_files):
        return
    finder = program_finder or shutil.which
    if finder("lizard") is None:
        report.add_error(
            "tool-missing",
            "External gate 'lizard' needs 'lizard', which is not on PATH. "
            "Install it with: %s" % get_install_hint("lizard"),
            CONFIG_RELATIVE_PATH,
            get_install_hint("lizard"),
        )
        return
    command = build_lizard_command(config, skip_directories, scope_files=scope_files)
    runner = command_runner or _run_subprocess
    exit_code, stdout, stderr = runner(command, root)
    combined = (stdout + "\n" + stderr).strip()
    raw_warnings = parse_lizard_warnings(combined)
    warnings = (
        [(loc, msg) for loc, msg in raw_warnings if loc.split(":", 1)[0] in scope_files]
        if scope_files is not None
        else raw_warnings
    )
    gate_exit = 0 if (exit_code == 0 or raw_warnings) else exit_code
    report.add_command_gate(
        CommandGateResult(
            name="lizard",
            command=" ".join(command),
            exit_code=gate_exit,
            output=combined[:600],
        )
    )
    _emit_lizard_warnings(warnings, config.severity, allow or {}, report)
    if exit_code != 0 and not raw_warnings:
        report.add_error(
            "lizard",
            "lizard exited %d: %s" % (exit_code, combined[:300]),
            CONFIG_RELATIVE_PATH,
        )


def build_lizard_command(
    config: LizardGateConfig,
    skip_directories: Iterable[str],
    scope_files: Optional[Set[str]] = None,
) -> List[str]:
    """Assemble the `lizard --warnings_only` invocation with configured thresholds."""
    command = [
        "lizard",
        "--warnings_only",
        "--CCN",
        str(config.max_ccn),
        "--length",
        str(config.max_nloc),
        "--arguments",
        str(config.max_arguments),
    ]
    for directory in sorted(set(skip_directories)):
        cleaned = directory.strip("/")
        if not cleaned:
            continue
        command.extend(["-x", "./%s/*" % cleaned, "-x", "*/%s/*" % cleaned])
    command.extend(config.extra_args)
    if scope_files is not None:
        command.extend(sorted(scope_files))
    else:
        command.append(".")
    return command


def parse_lizard_warnings(output: str) -> List[Tuple[str, str]]:
    """Parse `path:line: warning: ...` lines into `(location, message)` pairs."""
    parsed: List[Tuple[str, str]] = []
    for line in output.splitlines():
        match = LIZARD_WARNING_PATTERN.match(line.strip())
        if not match:
            continue
        path = _normalize_relative_path(match.group("path"))
        location = "%s:%s" % (path, match.group("line"))
        parsed.append((location, match.group("message").strip()))
    return parsed


def _emit_lizard_warnings(
    warnings: List[Tuple[str, str]],
    configured_severity: str,
    exempt_map: dict,
    report: CheckReport,
) -> None:
    severity = ERROR if configured_severity == "error" else WARNING
    for location, message in warnings:
        rel_path = location.split(":", 1)[0]
        if exempt_map and find_shape_exemption(rel_path, exempt_map) is not None:
            continue
        if severity == ERROR:
            report.add_error("lizard-complexity", message, location)
        else:
            report.add_warning("lizard-complexity", message, location)


def _normalize_relative_path(raw_path: str) -> str:
    cleaned = raw_path.replace("\\", "/").strip()
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned


def _run_subprocess(command: List[str], root: Path) -> Tuple[int, str, str]:
    completed = subprocess.run(
        command,
        cwd=str(root),
        capture_output=True,
        text=True,
    )
    return completed.returncode, completed.stdout or "", completed.stderr or ""

"""Optional Semgrep gate: `.sdlc/semgrep/` scan (`--metrics=off`) and `--test` verification."""

# SPEC: .sdlc/specs/external-gates/spec.md
# IMPLEMENTS: EXTGATE:REQ-002, EXTGATE:REQ-003, EXTGATE:REQ-005, EXTGATE:NFR-001

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple

from sdlc.checks.finding import CheckReport, CommandGateResult, ERROR, INFO, WARNING
from sdlc.config.loader import CONFIG_RELATIVE_PATH
from sdlc.config.schema.gates import SemgrepGateConfig
from sdlc.config.tooling import get_install_hint

YAML_EXTENSIONS = frozenset({".yml", ".yaml"})
CommandRunner = Callable[[List[str], Path], Tuple[int, str, str]]


def run_semgrep_gate(
    root: Path,
    config: SemgrepGateConfig,
    report: CheckReport,
    command_runner: Optional[CommandRunner] = None,
    program_finder: Optional[Callable[[str], Optional[str]]] = None,
    scope_files: Optional[Set[str]] = None,
) -> None:
    """Run Semgrep scan and optional `--test` suite when the gate is active."""
    if not _is_semgrep_active(root, config):
        return
    if scope_files is not None and not scope_files:
        return
    finder = program_finder or shutil.which
    if finder("semgrep") is None:
        message = (
            "External gate 'semgrep' needs 'semgrep', which is not on PATH. "
            "Install it with: %s" % get_install_hint("semgrep")
        )
        fix = get_install_hint("semgrep")
        if config.enabled is True:
            report.add_error("tool-missing", message, CONFIG_RELATIVE_PATH, fix)
        else:
            report.add_warning("tool-missing", message, CONFIG_RELATIVE_PATH, fix)
        return
    runner = command_runner or _run_subprocess
    _run_semgrep_scan(root, config, runner, report, scope_files=scope_files)
    if (
        scope_files is None
        and config.run_tests
        and _has_semgrep_test_fixtures(root, config.config)
    ):
        _run_semgrep_tests(root, config, runner, report)


def parse_semgrep_json(stdout: str) -> List[Dict[str, Any]]:
    """Extract normalized `{path, line, rule_id, message, severity}` items from Semgrep JSON."""
    if not stdout.strip():
        return []
    try:
        payload = json.loads(stdout)
    except ValueError:
        return []
    if not isinstance(payload, dict):
        return []
    results = payload.get("results", [])
    if not isinstance(results, list):
        return []
    parsed: List[Dict[str, Any]] = []
    for item in results:
        if not isinstance(item, dict):
            continue
        extra = item.get("extra") if isinstance(item.get("extra"), dict) else {}
        start = item.get("start") if isinstance(item.get("start"), dict) else {}
        parsed.append(
            {
                "path": str(item.get("path", "")).replace("\\", "/").lstrip("./"),
                "line": int(start.get("line", 1) or 1),
                "rule_id": str(item.get("check_id", "semgrep")),
                "message": str(extra.get("message", "")).strip()
                or "Semgrep rule matched.",
                "severity": str(extra.get("severity", "WARNING")).upper(),
            }
        )
    return parsed


def _is_semgrep_active(root: Path, config: SemgrepGateConfig) -> bool:
    if config.enabled is False:
        return False
    if config.enabled is True:
        return True
    return _has_semgrep_rules(root, config.config)


def _run_semgrep_scan(
    root: Path,
    config: SemgrepGateConfig,
    runner: CommandRunner,
    report: CheckReport,
    scope_files: Optional[Set[str]] = None,
) -> None:
    targets = sorted(scope_files) if scope_files is not None else ["."]
    command = (
        ["semgrep", "--config", config.config, "--metrics=off", "--json", "--quiet"]
        + list(config.extra_args)
        + targets
    )
    exit_code, stdout, stderr = runner(command, root)
    raw_findings = parse_semgrep_json(stdout)
    findings = (
        [item for item in raw_findings if item["path"] in scope_files]
        if scope_files is not None
        else raw_findings
    )
    combined = (stdout + "\n" + stderr).strip()
    gate_exit = 0 if (exit_code in (0, 1) or raw_findings) else exit_code
    report.add_command_gate(
        CommandGateResult(
            name="semgrep",
            command=" ".join(command),
            exit_code=gate_exit,
            output=combined[:600],
        )
    )
    for item in findings:
        severity = _resolve_finding_severity(config.severity, item["severity"])
        location = (
            "%s:%d" % (item["path"], item["line"]) if item["path"] else config.config
        )
        message = "[%s] %s" % (item["rule_id"], item["message"])
        _emit_finding(report, severity, "semgrep", message, location)
    if exit_code not in (0, 1) and not raw_findings:
        report.add_error(
            "semgrep",
            "semgrep exited %d: %s" % (exit_code, (stderr or stdout).strip()[:300]),
            config.config,
        )


def _run_semgrep_tests(
    root: Path,
    config: SemgrepGateConfig,
    runner: CommandRunner,
    report: CheckReport,
) -> None:
    command = ["semgrep", "--test", "--config", config.config, "--metrics=off"]
    exit_code, stdout, stderr = runner(command, root)
    combined = (stdout + "\n" + stderr).strip()
    report.add_command_gate(
        CommandGateResult(
            name="semgrep-test",
            command=" ".join(command),
            exit_code=exit_code,
            output=combined[:600],
        )
    )
    if exit_code != 0:
        report.add_error(
            "semgrep-test",
            "semgrep --test failed (exit %d): %s" % (exit_code, combined[:300]),
            config.config,
        )


def _has_semgrep_rules(root: Path, config_target: str) -> bool:
    target = Path(root) / config_target
    if target.is_file():
        return target.suffix.lower() in YAML_EXTENSIONS
    if not target.is_dir():
        return False
    for _, _, filenames in os.walk(str(target)):
        if any(Path(name).suffix.lower() in YAML_EXTENSIONS for name in filenames):
            return True
    return False


def _has_semgrep_test_fixtures(root: Path, config_target: str) -> bool:
    target = Path(root) / config_target
    if not target.is_dir():
        return False
    for _, _, filenames in os.walk(str(target)):
        for name in filenames:
            if name.startswith("."):
                continue
            if Path(name).suffix.lower() not in YAML_EXTENSIONS:
                return True
    return False


def _resolve_finding_severity(configured: str, raw_severity: str) -> str:
    if configured == "error":
        return ERROR
    if configured == "warning":
        return WARNING
    if raw_severity == "ERROR":
        return ERROR
    if raw_severity == "INFO":
        return INFO
    return WARNING


def _emit_finding(
    report: CheckReport,
    severity: str,
    check: str,
    message: str,
    location: str,
    fix: str = "",
) -> None:
    if severity == ERROR:
        report.add_error(check, message, location, fix)
    elif severity == INFO:
        report.add_info(check, message, location, fix)
    else:
        report.add_warning(check, message, location, fix)


def _run_subprocess(command: List[str], root: Path) -> Tuple[int, str, str]:
    completed = subprocess.run(
        command,
        cwd=str(root),
        capture_output=True,
        text=True,
    )
    return completed.returncode, completed.stdout or "", completed.stderr or ""

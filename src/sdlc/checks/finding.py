"""Structured finding and report models shared across every check module."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-001, CLI:NFR-001, FIX:REQ-001, FIX:REQ-003

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

ERROR = "ERROR"
WARNING = "WARNING"
INFO = "INFO"

EXIT_CLEAN = 0
EXIT_WARNINGS = 1
EXIT_ERRORS = 2


def get_finding_severity(configured: str) -> str:
    """Map a configured severity (`error`, `warning`, `info`) to a finding severity.

    `info` is reported but never fails `--strict`; anything unrecognised is a
    warning, the safe default for a value the config parser already rejected.
    """
    return {"error": ERROR, "info": INFO}.get(configured, WARNING)


@dataclass(frozen=True)
class Finding:
    severity: str
    check: str
    message: str
    location: str = ""
    fix: str = ""

    def to_dict(self) -> Dict[str, str]:
        return {
            "severity": self.severity,
            "check": self.check,
            "message": self.message,
            "location": self.location,
            "fix": self.fix,
        }


@dataclass(frozen=True)
class CommandGateResult:
    name: str
    command: str
    exit_code: int
    output: str

    def is_passing(self) -> bool:
        return self.exit_code == 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "command": self.command,
            "exit_code": self.exit_code,
            "passed": self.is_passing(),
            "output": self.output,
        }


@dataclass
class CheckReport:
    findings: List[Finding] = field(default_factory=list)
    command_gates: List[CommandGateResult] = field(default_factory=list)
    specs: List[Dict[str, Any]] = field(default_factory=list)

    def add_error(
        self, check: str, message: str, location: str = "", fix: str = ""
    ) -> None:
        self.findings.append(Finding(ERROR, check, message, location, fix))

    def add_warning(
        self, check: str, message: str, location: str = "", fix: str = ""
    ) -> None:
        self.findings.append(Finding(WARNING, check, message, location, fix))

    def add_info(
        self, check: str, message: str, location: str = "", fix: str = ""
    ) -> None:
        self.findings.append(Finding(INFO, check, message, location, fix))

    def add_command_gate(self, gate: CommandGateResult) -> None:
        self.command_gates.append(gate)

    def get_counts(self) -> Dict[str, int]:
        return {
            "errors": sum(1 for item in self.findings if item.severity == ERROR),
            "warnings": sum(1 for item in self.findings if item.severity == WARNING),
            "info": sum(1 for item in self.findings if item.severity == INFO),
        }

    def get_exit_code(self, strict: bool = False) -> int:
        counts = self.get_counts()
        failed_gate = any(not gate.is_passing() for gate in self.command_gates)
        if counts["errors"] > 0 or failed_gate:
            return EXIT_ERRORS
        if strict and counts["warnings"] > 0:
            return EXIT_WARNINGS
        return EXIT_CLEAN

    def to_dict(self, strict: bool = False) -> Dict[str, Any]:
        counts = self.get_counts()
        counts["exit_code"] = self.get_exit_code(strict=strict)
        return {
            "summary": counts,
            "command_gates": [gate.to_dict() for gate in self.command_gates],
            "specs": self.specs,
            "findings": [item.to_dict() for item in self.findings],
        }

"""Typed configuration and parser for optional `semgrep` and `lizard` external gates."""

# SPEC: .sdlc/specs/external-gates/spec.md
# IMPLEMENTS: EXTGATE:REQ-001, EXTGATE:NFR-001

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple, Union

from sdlc.config.schema.coerce import is_option_enabled, parse_optional_int, parse_text

DEFAULT_SEMGREP_CONFIG = ".sdlc/semgrep"
GATE_SEVERITIES = ("auto", "warning", "error")


@dataclass(frozen=True)
class SemgrepGateConfig:
    enabled: Union[bool, str] = "auto"
    config: str = DEFAULT_SEMGREP_CONFIG
    run_tests: bool = True
    severity: str = "auto"
    extra_args: Tuple[str, ...] = ()


@dataclass(frozen=True)
class LizardGateConfig:
    enabled: bool = False
    max_ccn: int = 15
    max_nloc: int = 50
    max_arguments: int = 6
    severity: str = "warning"
    extra_args: Tuple[str, ...] = ()


@dataclass(frozen=True)
class ExternalGatesConfig:
    semgrep: SemgrepGateConfig = field(default_factory=SemgrepGateConfig)
    lizard: LizardGateConfig = field(default_factory=LizardGateConfig)
    checkers: Tuple[str, ...] = ()


def parse_gates_section(section: Any, errors: List[str]) -> ExternalGatesConfig:
    """Parse `.sdlc/config.json` -> `gates` into typed Semgrep, Lizard, and checker configs."""
    if section is None:
        return ExternalGatesConfig()
    if not isinstance(section, dict):
        errors.append("gates must be a JSON object.")
        return ExternalGatesConfig()
    return ExternalGatesConfig(
        semgrep=_parse_semgrep_gate(section.get("semgrep"), errors),
        lizard=_parse_lizard_gate(section.get("lizard"), errors),
        checkers=_parse_extra_args(section.get("checkers", ()), "gates", errors),
    )


def _parse_semgrep_gate(section: Any, errors: List[str]) -> SemgrepGateConfig:
    if section is None:
        return SemgrepGateConfig()
    if not isinstance(section, dict):
        errors.append("gates.semgrep must be a JSON object.")
        return SemgrepGateConfig()
    config_path = parse_text(section, "config", errors) or DEFAULT_SEMGREP_CONFIG
    return SemgrepGateConfig(
        enabled=_parse_semgrep_enabled(section.get("enabled", "auto"), errors),
        config=config_path,
        run_tests=is_option_enabled(
            section, "gates.semgrep", "run_tests", True, errors
        ),
        severity=_parse_gate_severity(
            section.get("severity", "auto"),
            "gates.semgrep",
            GATE_SEVERITIES,
            "auto",
            errors,
        ),
        extra_args=_parse_extra_args(
            section.get("extra_args", ()), "gates.semgrep", errors
        ),
    )


def _parse_lizard_gate(section: Any, errors: List[str]) -> LizardGateConfig:
    if section is None:
        return LizardGateConfig()
    if not isinstance(section, dict):
        errors.append("gates.lizard must be a JSON object.")
        return LizardGateConfig()
    max_ccn = parse_optional_int(section, "gates.lizard", "max_ccn", errors)
    max_nloc = parse_optional_int(section, "gates.lizard", "max_nloc", errors)
    max_arguments = parse_optional_int(section, "gates.lizard", "max_arguments", errors)
    return LizardGateConfig(
        enabled=is_option_enabled(section, "gates.lizard", "enabled", False, errors),
        max_ccn=15 if max_ccn is None else max_ccn,
        max_nloc=50 if max_nloc is None else max_nloc,
        max_arguments=6 if max_arguments is None else max_arguments,
        severity=_parse_gate_severity(
            section.get("severity", "warning"),
            "gates.lizard",
            ("warning", "error"),
            "warning",
            errors,
        ),
        extra_args=_parse_extra_args(
            section.get("extra_args", ()), "gates.lizard", errors
        ),
    )


def _parse_semgrep_enabled(value: Any, errors: List[str]) -> Union[bool, str]:
    if isinstance(value, bool) or value == "auto":
        return value
    errors.append("gates.semgrep.enabled must be true, false, or 'auto'.")
    return "auto"


def _parse_gate_severity(
    value: Any,
    section_name: str,
    allowed: Tuple[str, ...],
    default: str,
    errors: List[str],
) -> str:
    if isinstance(value, str) and value in allowed:
        return value
    errors.append("%s.severity must be one of %s." % (section_name, ", ".join(allowed)))
    return default


def _parse_extra_args(
    value: Any, section_name: str, errors: List[str]
) -> Tuple[str, ...]:
    if not value:
        return ()
    if isinstance(value, (list, tuple)) and all(
        isinstance(item, str) for item in value
    ):
        return tuple(value)
    errors.append("%s.extra_args must be a list of strings." % section_name)
    return ()

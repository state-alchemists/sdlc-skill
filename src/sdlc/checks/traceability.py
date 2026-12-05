"""Bridge to the canonical `sdlc-validate.py` traceability gate (RULE-004)."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-001, CLI:NFR-001

from __future__ import annotations

import importlib.util
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any, Dict, List, Optional, Tuple

from sdlc.checks.finding import CheckReport
from sdlc.config.loader import get_bundled_assets_root

# Keys owned by the v2 engine; stripped before handing config to legacy validator.
ENGINE_ONLY_CONFIG_KEYS = frozenset({"shape", "naming", "agent", "commands"})


@dataclass
class TraceabilityContext:
    specs_by_slug: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    tags: List[Any] = field(default_factory=list)
    validator_config: Dict[str, Any] = field(default_factory=dict)
    validator_module: Optional[ModuleType] = None


def run_traceability_check(
    root: Path,
    report: CheckReport,
    only_feature: Optional[str] = None,
    raw_config: Optional[Dict[str, Any]] = None,
) -> TraceabilityContext:
    """Run canonical `sdlc-validate.py` and return parsed specs/tags for reuse."""
    validator = _load_validator_module(root)
    if validator is None:
        report.add_error(
            "validator-missing",
            "Could not locate sdlc-validate.py under .sdlc/tools/ or bundled assets.",
        )
        return TraceabilityContext()
    legacy_report = validator.Report()
    validator_config = _build_legacy_config(validator, raw_config, legacy_report)
    validator.validate_project(
        str(root),
        only_feature=only_feature,
        report=legacy_report,
        config=validator_config,
    )
    for finding in legacy_report.findings:
        report.findings.append(
            _convert_finding(finding)
        )
    return _collect_context(validator, root, validator_config)


def _load_validator_module(root: Path) -> Optional[ModuleType]:
    candidates = [
        root / ".sdlc" / "tools" / "sdlc-validate.py",
        get_bundled_assets_root() / "tools" / "sdlc-validate.py",
    ]
    for path in candidates:
        if path.is_file():
            spec = importlib.util.spec_from_file_location("_sdlc_validate_canonical", str(path))
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                return module
    return None


def _build_legacy_config(
    validator: ModuleType,
    raw_config: Optional[Dict[str, Any]],
    legacy_report: Any,
) -> Dict[str, Any]:
    config = validator.get_default_config()
    if not raw_config:
        return config
    for section_name, section in sorted(raw_config.items()):
        if section_name in ENGINE_ONLY_CONFIG_KEYS:
            continue
        if section_name not in config:
            validator.report_config(
                legacy_report,
                "Unknown config section '%s'." % section_name,
                legacy_report.warn,
            )
            continue
        if not isinstance(section, dict):
            validator.report_config(
                legacy_report,
                "Config section '%s' must be an object." % section_name,
            )
            continue
        validator.merge_config_section(config, section_name, section, legacy_report)
    return config


def _collect_context(
    validator: ModuleType, root: Path, validator_config: Dict[str, Any]
) -> TraceabilityContext:
    spec_paths = validator.get_spec_paths_by_slug(str(root))
    specs_by_slug: Dict[str, Dict[str, Any]] = {}
    silent_report = validator.Report()
    for slug, spec_path in sorted(spec_paths.items()):
        text = validator.read_file_text(spec_path)
        if text is None:
            continue
        spec = validator.parse_spec(text, validator_config)
        spec["path"] = spec_path
        spec["feature_key"] = validator.resolve_feature_key(
            spec, slug, spec_path, silent_report
        )
        specs_by_slug[slug] = spec
    tags = validator.collect_traceability_tags(
        str(root), validator_config, silent_report, ()
    )
    return TraceabilityContext(
        specs_by_slug=specs_by_slug,
        tags=tags,
        validator_config=validator_config,
        validator_module=validator,
    )


def _convert_finding(finding: Tuple[str, str, str, str]) -> Any:
    from sdlc.checks.finding import Finding

    severity, check, message, location = finding
    return Finding(severity=severity, check=check, message=message, location=location)

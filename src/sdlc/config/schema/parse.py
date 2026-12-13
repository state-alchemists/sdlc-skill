"""Turning raw `.sdlc/config.json` sections into typed records."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002, CLI:REQ-003

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from sdlc.config.schema.coerce import (
    parse_allow_map,
    is_option_enabled,
    parse_optional_int,
    parse_optional_ratio,
    parse_severity,
    parse_text,
    parse_word_list,
)
from sdlc.config.schema.gates import parse_gates_section
from sdlc.config.schema.types import (
    AgentConfig,
    CommandsConfig,
    EngineConfig,
    NamingConfig,
    ShapeConfig,
)
from sdlc.config.schema.words import (
    DEFAULT_ALLOWED_ACTIONS,
    DEFAULT_ALLOWED_SHORT_NAMES,
    DEFAULT_BOOL_PREFIXES,
    DEFAULT_BOOL_SUFFIXES,
    DEFAULT_DENIED_CONTRACTIONS,
    DEFAULT_DENIED_FILE_STEMS,
    DEFAULT_DENIED_NAMES,
)

DEFAULT_DOCS_ROOT = ".sdlc/docs"
AGENT_RUNNERS = ("auto", "zrb", "claude", "codex", "agy")


def parse_engine_config(raw: Dict[str, Any]) -> Tuple[EngineConfig, List[str]]:
    """Parse raw `.sdlc/config.json` dict into a typed EngineConfig and error list."""
    errors: List[str] = []
    return (
        EngineConfig(
            docs_root=_parse_docs_root(raw, errors),
            shape=_parse_shape_section(raw.get("shape"), errors),
            naming=_parse_naming_section(raw.get("naming"), errors),
            agent=_parse_agent_section(raw.get("agent"), errors),
            commands=_parse_commands_section(raw.get("commands"), errors),
            gates=parse_gates_section(raw.get("gates"), errors),
            raw=dict(raw),
        ),
        errors,
    )


def _parse_docs_root(raw: Dict[str, Any], errors: List[str]) -> str:
    layout = raw.get("layout")
    if not isinstance(layout, dict) or "docs_root" not in layout:
        return DEFAULT_DOCS_ROOT
    value = layout["docs_root"]
    if not isinstance(value, str) or not value.strip() or value.startswith("/"):
        errors.append("layout.docs_root must be a relative path inside the repository.")
        return DEFAULT_DOCS_ROOT
    parts = value.replace("\\", "/").strip("/").split("/")
    if any(part in ("", ".", "..") for part in parts):
        errors.append("layout.docs_root must not escape the repository root.")
        return DEFAULT_DOCS_ROOT
    return "/".join(parts)


def _parse_shape_section(section: Any, errors: List[str]) -> ShapeConfig:
    if section is None:
        return ShapeConfig(enabled=False)
    if not isinstance(section, dict):
        errors.append("shape must be a JSON object.")
        return ShapeConfig(enabled=False)
    return ShapeConfig(
        enabled=is_option_enabled(section, "shape", "enabled", True, errors),
        severity=parse_severity(section, "shape", errors),
        max_file_lines=parse_optional_int(section, "shape", "max_file_lines", errors),
        max_function_lines=parse_optional_int(
            section, "shape", "max_function_lines", errors
        ),
        max_requirements_per_file=parse_optional_int(
            section, "shape", "max_requirements_per_file", errors
        ),
        max_files_per_directory=parse_optional_int(
            section, "shape", "max_files_per_directory", errors
        ),
        max_requirements_per_spec=parse_optional_int(
            section, "shape", "max_requirements_per_spec", errors
        ),
        max_document_lines=parse_optional_int(
            section, "shape", "max_document_lines", errors
        ),
        public_above_private=is_option_enabled(
            section, "shape", "public_above_private", False, errors
        ),
        caller_above_callee=is_option_enabled(
            section, "shape", "caller_above_callee", False, errors
        ),
        enforce_layout_dependencies=is_option_enabled(
            section, "shape", "enforce_layout_dependencies", False, errors
        ),
        check_import_cycles=is_option_enabled(
            section, "shape", "check_import_cycles", False, errors
        ),
        max_comment_ratio=parse_optional_ratio(
            section, "shape", "max_comment_ratio", errors
        ),
        check_restating_comments=is_option_enabled(
            section, "shape", "check_restating_comments", False, errors
        ),
        check_excuse_comments=is_option_enabled(
            section, "shape", "check_excuse_comments", False, errors
        ),
        allow=parse_allow_map(section.get("allow", {}), "shape", errors),
    )


def _parse_naming_section(section: Any, errors: List[str]) -> NamingConfig:
    if section is None:
        return NamingConfig(enabled=False)
    if not isinstance(section, dict):
        errors.append("naming must be a JSON object.")
        return NamingConfig(enabled=False)
    min_length = parse_optional_int(section, "naming", "min_identifier_length", errors)
    max_length = parse_optional_int(section, "naming", "max_identifier_length", errors)
    return NamingConfig(
        enabled=is_option_enabled(section, "naming", "enabled", True, errors),
        severity=parse_severity(section, "naming", errors),
        enforce_bool_prefix=is_option_enabled(
            section, "naming", "enforce_bool_prefix", True, errors
        ),
        bool_prefixes=parse_word_list(
            section, "naming", "bool_prefixes", DEFAULT_BOOL_PREFIXES, errors
        ),
        bool_suffixes=parse_word_list(
            section, "naming", "bool_suffixes", DEFAULT_BOOL_SUFFIXES, errors
        ),
        enforce_action_prefix=is_option_enabled(
            section, "naming", "enforce_action_prefix", True, errors
        ),
        allowed_actions=parse_word_list(
            section, "naming", "allowed_actions", DEFAULT_ALLOWED_ACTIONS, errors
        ),
        denied_file_stems=parse_word_list(
            section, "naming", "denied_file_stems", DEFAULT_DENIED_FILE_STEMS, errors
        ),
        denied_names=parse_word_list(
            section, "naming", "denied_names", DEFAULT_DENIED_NAMES, errors
        ),
        denied_contractions=parse_word_list(
            section,
            "naming",
            "denied_contractions",
            DEFAULT_DENIED_CONTRACTIONS,
            errors,
        ),
        allowed_short_names=parse_word_list(
            section,
            "naming",
            "allowed_short_names",
            DEFAULT_ALLOWED_SHORT_NAMES,
            errors,
        ),
        min_identifier_length=2 if min_length is None else min_length,
        max_identifier_length=48 if max_length is None else max_length,
        forbid_context_duplication=is_option_enabled(
            section, "naming", "forbid_context_duplication", True, errors
        ),
        allow=parse_allow_map(section.get("allow", {}), "naming", errors),
    )


def _parse_agent_section(section: Any, errors: List[str]) -> AgentConfig:
    if section is None:
        return AgentConfig()
    if not isinstance(section, dict):
        errors.append("agent must be a JSON object.")
        return AgentConfig()
    runner = section.get("runner", "auto")
    if runner not in AGENT_RUNNERS:
        errors.append("agent.runner must be one of %s." % ", ".join(AGENT_RUNNERS))
        runner = "auto"
    max_retries = parse_optional_int(section, "agent", "max_retries", errors)
    max_depth = parse_optional_int(section, "agent", "max_depth", errors)
    model = section.get("model")
    if model is not None and not isinstance(model, str):
        errors.append("agent.model must be a string or null.")
        model = None
    return AgentConfig(
        runner=runner,
        max_retries=2 if max_retries is None else max_retries,
        max_depth=1 if max_depth is None else max_depth,
        model=model,
    )


def _parse_commands_section(section: Any, errors: List[str]) -> CommandsConfig:
    if section is None:
        return CommandsConfig()
    if not isinstance(section, dict):
        errors.append("commands must be a JSON object.")
        return CommandsConfig()
    return CommandsConfig(
        test=parse_text(section, "test", errors),
        lint=parse_text(section, "lint", errors),
        runtime_verify=parse_text(section, "runtime_verify", errors),
    )

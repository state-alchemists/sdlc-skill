"""Turning raw `.sdlc/config.json` sections into typed records."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002, CLI:REQ-003

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from sdlc.config.schema.coerce import (
    is_option_enabled,
    parse_allow_map,
    parse_optional_int,
    parse_severity,
    parse_text,
    parse_word_list,
)
from sdlc.config.schema.gates import parse_gates_section
from sdlc.config.schema.migrate import is_legacy_config_dict, migrate_legacy_config_dict
from sdlc.config.schema.opinions import (
    parse_comments_opinion,
    parse_complexity_opinion,
    parse_file_size_opinion,
    parse_lines_opinion,
    parse_order_opinion,
    parse_organization_opinion,
    parse_ratchet_section,
)
from sdlc.config.schema.opinions_naming import parse_naming_opinion
from sdlc.config.schema.types import (
    AgentConfig,
    CommandsConfig,
    EngineConfig,
    OpinionsConfig,
    ShapeConfig,
)

DEFAULT_DOCS_ROOT = ".sdlc/docs"
AGENT_RUNNERS = ("auto", "zrb", "claude", "codex", "agy")


def parse_engine_config(raw: Dict[str, Any]) -> Tuple[EngineConfig, List[str]]:
    """Parse raw `.sdlc/config.json` dict into a typed EngineConfig and error list."""
    errors: List[str] = []
    legacy = is_legacy_config_dict(raw)
    normalized = migrate_legacy_config_dict(raw) if legacy else dict(raw)
    shared_allow = parse_allow_map(normalized.get("allow", {}), "allow", errors)
    opinions = _parse_opinions_section(normalized.get("opinions"), shared_allow, errors)
    shape = _build_legacy_shape_view(opinions)
    return (
        EngineConfig(
            docs_root=_parse_docs_root(normalized, errors),
            languages=_parse_languages(normalized.get("languages"), errors),
            opinions=opinions,
            shape=shape,
            naming=opinions.naming,
            ratchet=parse_ratchet_section(normalized.get("ratchet"), errors),
            agent=_parse_agent_section(normalized.get("agent"), errors),
            commands=_parse_commands_section(normalized.get("commands"), errors),
            gates=parse_gates_section(normalized.get("gates"), errors),
            allow=shared_allow,
            is_legacy_schema=legacy,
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


def _parse_languages(section: Any, errors: List[str]) -> Tuple[str, ...]:
    if section is None:
        return ("auto",)
    if isinstance(section, list) and all(isinstance(item, str) for item in section):
        cleaned = tuple(item.strip().lower() for item in section if item.strip())
        return cleaned or ("auto",)
    errors.append("languages must be a list of language names or ['auto'].")
    return ("auto",)


def _parse_opinions_section(
    section: Any, shared_allow: Dict[str, str], errors: List[str]
) -> OpinionsConfig:
    if section is None:
        return _apply_shared_allow(OpinionsConfig(), shared_allow)
    if not isinstance(section, dict):
        errors.append("opinions must be a JSON object.")
        return _apply_shared_allow(OpinionsConfig(), shared_allow)
    opinions = OpinionsConfig(
        lines=parse_lines_opinion(section.get("lines"), errors),
        file_size=parse_file_size_opinion(section.get("file_size"), errors),
        complexity=parse_complexity_opinion(section.get("complexity"), errors),
        organization=parse_organization_opinion(section.get("organization"), errors),
        naming=parse_naming_opinion(section.get("naming"), errors),
        order=parse_order_opinion(section.get("order"), errors),
        comments=parse_comments_opinion(section.get("comments"), errors),
    )
    return _apply_shared_allow(opinions, shared_allow)


def _apply_shared_allow(
    opinions: OpinionsConfig, shared_allow: Dict[str, str]
) -> OpinionsConfig:
    if not shared_allow:
        return opinions
    from dataclasses import replace

    return OpinionsConfig(
        lines=replace(opinions.lines, allow={**shared_allow, **opinions.lines.allow}),
        file_size=replace(
            opinions.file_size, allow={**shared_allow, **opinions.file_size.allow}
        ),
        complexity=replace(
            opinions.complexity, allow={**shared_allow, **opinions.complexity.allow}
        ),
        organization=replace(
            opinions.organization,
            allow={**shared_allow, **opinions.organization.allow},
        ),
        naming=replace(
            opinions.naming, allow={**shared_allow, **opinions.naming.allow}
        ),
        order=replace(opinions.order, allow={**shared_allow, **opinions.order.allow}),
        comments=replace(
            opinions.comments, allow={**shared_allow, **opinions.comments.allow}
        ),
    )


def _build_legacy_shape_view(opinions: OpinionsConfig) -> ShapeConfig:
    """Project `opinions` onto `ShapeConfig` so legacy callers remain consistent."""
    lines = opinions.lines
    org = opinions.organization
    order = opinions.order
    comments = opinions.comments
    merged_allow = {
        **comments.allow,
        **order.allow,
        **org.allow,
        **lines.allow,
    }
    return ShapeConfig(
        enabled=(lines.enabled or org.enabled or order.enabled or comments.enabled),
        severity=lines.severity,
        max_file_lines=lines.max_file_lines if lines.enabled else None,
        max_function_lines=lines.max_function_lines if lines.enabled else None,
        max_document_lines=lines.max_document_lines if lines.enabled else None,
        max_spec_lines=lines.max_spec_lines if lines.enabled else None,
        max_files_per_directory=org.max_files_per_directory if org.enabled else None,
        max_requirements_per_file=(
            org.max_requirements_per_file if org.enabled else None
        ),
        max_requirements_per_spec=(
            org.max_requirements_per_spec if org.enabled else None
        ),
        public_above_private=order.enabled and order.public_above_private,
        caller_above_callee=order.enabled and order.caller_above_callee,
        enforce_layout_dependencies=org.enabled and org.enforce_layout_dependencies,
        check_import_cycles=org.enabled and org.check_import_cycles,
        max_comment_ratio=comments.max_comment_ratio if comments.enabled else None,
        check_restating_comments=comments.enabled and comments.check_restating_comments,
        check_excuse_comments=comments.enabled and comments.check_excuse_comments,
        allow=merged_allow,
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
    max_retries = parse_optional_int(section, "agent", "max_retries", errors, 2)
    max_depth = parse_optional_int(section, "agent", "max_depth", errors, 1)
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
        typecheck=parse_text(section, "typecheck", errors),
        format_check=parse_text(section, "format_check", errors),
        runtime_verify=parse_text(section, "runtime_verify", errors),
    )

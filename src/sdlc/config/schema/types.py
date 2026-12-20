"""Typed configuration records the engine reads at runtime."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002, CLI:REQ-003

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple

from sdlc.config.schema.gates import ExternalGatesConfig
from sdlc.config.schema.opinions_types import (
    CommentsOpinionConfig,
    ComplexityOpinionConfig,
    FileSizeOpinionConfig,
    LayerRuleConfig,
    LinesOpinionConfig,
    OrderOpinionConfig,
    OrganizationOpinionConfig,
    RatchetConfig,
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


@dataclass(frozen=True)
class ShapeConfig:
    enabled: bool = True
    severity: str = "warning"
    max_file_lines: Optional[int] = 300
    max_function_lines: Optional[int] = 50
    max_requirements_per_file: Optional[int] = 10
    max_files_per_directory: Optional[int] = 10
    max_requirements_per_spec: Optional[int] = 10
    max_document_lines: Optional[int] = 250
    max_spec_lines: Optional[int] = 450
    public_above_private: bool = False
    caller_above_callee: bool = False
    enforce_layout_dependencies: bool = False
    check_import_cycles: bool = False
    max_comment_ratio: Optional[float] = 0.25
    check_restating_comments: bool = True
    check_excuse_comments: bool = True
    allow: Dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class NamingConfig:
    enabled: bool = False
    severity: str = "warning"
    enforce_bool_prefix: bool = True
    bool_prefixes: Tuple[str, ...] = DEFAULT_BOOL_PREFIXES
    bool_suffixes: Tuple[str, ...] = DEFAULT_BOOL_SUFFIXES
    enforce_action_prefix: bool = True
    allowed_actions: Tuple[str, ...] = DEFAULT_ALLOWED_ACTIONS
    denied_file_stems: Tuple[str, ...] = DEFAULT_DENIED_FILE_STEMS
    denied_names: Tuple[str, ...] = DEFAULT_DENIED_NAMES
    denied_contractions: Tuple[str, ...] = DEFAULT_DENIED_CONTRACTIONS
    allowed_short_names: Tuple[str, ...] = DEFAULT_ALLOWED_SHORT_NAMES
    min_identifier_length: int = 2
    max_identifier_length: int = 48
    forbid_context_duplication: bool = True
    forbid_contractions: bool = True
    check_file_stems: bool = True
    check_variables_and_params: bool = False
    enforce_language_casing: bool = False
    one_verb_per_meaning: bool = False
    language_idiom_exemptions: bool = True
    allow: Dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class OpinionsConfig:
    lines: LinesOpinionConfig = field(default_factory=LinesOpinionConfig)
    file_size: FileSizeOpinionConfig = field(default_factory=FileSizeOpinionConfig)
    complexity: ComplexityOpinionConfig = field(default_factory=ComplexityOpinionConfig)
    organization: OrganizationOpinionConfig = field(
        default_factory=OrganizationOpinionConfig
    )
    naming: NamingConfig = field(default_factory=NamingConfig)
    order: OrderOpinionConfig = field(default_factory=OrderOpinionConfig)
    comments: CommentsOpinionConfig = field(default_factory=CommentsOpinionConfig)


@dataclass(frozen=True)
class AgentConfig:
    runner: str = "auto"
    max_retries: int = 2
    max_depth: int = 1
    model: Optional[str] = None


@dataclass(frozen=True)
class CommandsConfig:
    test: str = ""
    lint: str = ""
    typecheck: str = ""
    format_check: str = ""
    runtime_verify: str = ""


@dataclass(frozen=True)
class EngineConfig:
    docs_root: str = ".sdlc/docs"
    languages: Tuple[str, ...] = ("auto",)
    opinions: OpinionsConfig = field(default_factory=OpinionsConfig)
    shape: ShapeConfig = field(default_factory=ShapeConfig)
    naming: NamingConfig = field(default_factory=NamingConfig)
    ratchet: RatchetConfig = field(default_factory=RatchetConfig)
    agent: AgentConfig = field(default_factory=AgentConfig)
    commands: CommandsConfig = field(default_factory=CommandsConfig)
    gates: ExternalGatesConfig = field(default_factory=ExternalGatesConfig)
    allow: Dict[str, str] = field(default_factory=dict)
    is_legacy_schema: bool = False
    raw: Dict[str, Any] = field(default_factory=dict)


__all__ = [
    "AgentConfig",
    "CommandsConfig",
    "CommentsOpinionConfig",
    "ComplexityOpinionConfig",
    "EngineConfig",
    "FileSizeOpinionConfig",
    "LayerRuleConfig",
    "LinesOpinionConfig",
    "NamingConfig",
    "OpinionsConfig",
    "OrderOpinionConfig",
    "OrganizationOpinionConfig",
    "RatchetConfig",
    "ShapeConfig",
]

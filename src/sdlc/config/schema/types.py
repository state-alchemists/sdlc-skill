"""Typed configuration records the engine reads at runtime."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002, CLI:REQ-003

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple

from sdlc.config.schema.gates import ExternalGatesConfig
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
    enabled: bool = False
    severity: str = "warning"
    max_file_lines: Optional[int] = None
    max_function_lines: Optional[int] = None
    max_requirements_per_file: Optional[int] = None
    max_files_per_directory: Optional[int] = None
    max_requirements_per_spec: Optional[int] = None
    max_document_lines: Optional[int] = None
    public_above_private: bool = False
    caller_above_callee: bool = False
    enforce_layout_dependencies: bool = False
    check_import_cycles: bool = False
    max_comment_ratio: Optional[float] = None
    check_restating_comments: bool = False
    check_excuse_comments: bool = False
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
    allow: Dict[str, str] = field(default_factory=dict)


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
    runtime_verify: str = ""


@dataclass(frozen=True)
class EngineConfig:
    docs_root: str = ".sdlc/docs"
    shape: ShapeConfig = field(default_factory=ShapeConfig)
    naming: NamingConfig = field(default_factory=NamingConfig)
    agent: AgentConfig = field(default_factory=AgentConfig)
    commands: CommandsConfig = field(default_factory=CommandsConfig)
    gates: ExternalGatesConfig = field(default_factory=ExternalGatesConfig)
    raw: Dict[str, Any] = field(default_factory=dict)

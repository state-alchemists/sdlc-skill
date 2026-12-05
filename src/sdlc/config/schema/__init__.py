"""Configuration schema, defaults, and validation for the SDLC engine."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002, CLI:REQ-003

from sdlc.config.schema.parse import parse_engine_config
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

__all__ = [
    "AgentConfig",
    "CommandsConfig",
    "EngineConfig",
    "NamingConfig",
    "ShapeConfig",
    "parse_engine_config",
    "DEFAULT_ALLOWED_ACTIONS",
    "DEFAULT_ALLOWED_SHORT_NAMES",
    "DEFAULT_BOOL_PREFIXES",
    "DEFAULT_BOOL_SUFFIXES",
    "DEFAULT_DENIED_CONTRACTIONS",
    "DEFAULT_DENIED_FILE_STEMS",
    "DEFAULT_DENIED_NAMES",
]

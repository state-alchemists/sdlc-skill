"""Configuration schema, defaults, migration, and validation for the SDLC engine."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002, CLI:REQ-003

from sdlc.config.schema.migrate import is_legacy_config_dict, migrate_legacy_config_dict
from sdlc.config.schema.parse import parse_engine_config
from sdlc.config.schema.types import (
    AgentConfig,
    CommandsConfig,
    CommentsOpinionConfig,
    ComplexityOpinionConfig,
    EngineConfig,
    FileSizeOpinionConfig,
    LayerRuleConfig,
    LinesOpinionConfig,
    NamingConfig,
    OpinionsConfig,
    OrderOpinionConfig,
    OrganizationOpinionConfig,
    RatchetConfig,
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
    "is_legacy_config_dict",
    "migrate_legacy_config_dict",
    "parse_engine_config",
    "DEFAULT_ALLOWED_ACTIONS",
    "DEFAULT_ALLOWED_SHORT_NAMES",
    "DEFAULT_BOOL_PREFIXES",
    "DEFAULT_BOOL_SUFFIXES",
    "DEFAULT_DENIED_CONTRACTIONS",
    "DEFAULT_DENIED_FILE_STEMS",
    "DEFAULT_DENIED_NAMES",
]

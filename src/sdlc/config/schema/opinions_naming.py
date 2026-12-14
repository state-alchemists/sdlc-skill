"""Parser for `opinions.naming` configuration."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-003

from __future__ import annotations

from typing import Any, Dict, List

from sdlc.config.schema.coerce import (
    is_option_enabled,
    parse_allow_map,
    parse_optional_int,
    parse_severity,
    parse_word_list,
)
from sdlc.config.schema.types import NamingConfig
from sdlc.config.schema.words import (
    DEFAULT_ALLOWED_ACTIONS,
    DEFAULT_ALLOWED_SHORT_NAMES,
    DEFAULT_BOOL_PREFIXES,
    DEFAULT_BOOL_SUFFIXES,
    DEFAULT_DENIED_CONTRACTIONS,
    DEFAULT_DENIED_FILE_STEMS,
    DEFAULT_DENIED_NAMES,
)


def parse_naming_opinion(section: Any, errors: List[str]) -> NamingConfig:
    """Parse `opinions.naming` preserving defaults for omitted keys."""
    d = NamingConfig()
    if section is None:
        return d
    if not isinstance(section, dict):
        errors.append("opinions.naming must be a JSON object.")
        return d
    p = "opinions.naming"
    flags = _parse_naming_flags(section, d, p, errors)
    lists = _parse_naming_lists(section, p, errors)
    min_len = parse_optional_int(
        section, p, "min_identifier_length", errors, d.min_identifier_length
    )
    max_len = parse_optional_int(
        section, p, "max_identifier_length", errors, d.max_identifier_length
    )
    return NamingConfig(
        enabled=is_option_enabled(section, p, "enabled", True, errors),
        severity=parse_severity(section, p, errors),
        min_identifier_length=d.min_identifier_length if min_len is None else min_len,
        max_identifier_length=d.max_identifier_length if max_len is None else max_len,
        allow=parse_allow_map(section.get("allow", {}), p, errors),
        **flags,
        **lists,
    )


def _parse_naming_flags(
    section: Dict[str, Any], d: NamingConfig, p: str, errors: List[str]
) -> Dict[str, bool]:
    flag_names = (
        "enforce_bool_prefix",
        "enforce_action_prefix",
        "forbid_context_duplication",
        "forbid_contractions",
        "check_file_stems",
        "check_variables_and_params",
        "enforce_language_casing",
        "one_verb_per_meaning",
        "language_idiom_exemptions",
    )
    return {
        name: is_option_enabled(section, p, name, getattr(d, name), errors)
        for name in flag_names
    }


def _parse_naming_lists(
    section: Dict[str, Any], p: str, errors: List[str]
) -> Dict[str, Any]:
    defaults = (
        ("bool_prefixes", DEFAULT_BOOL_PREFIXES),
        ("bool_suffixes", DEFAULT_BOOL_SUFFIXES),
        ("allowed_actions", DEFAULT_ALLOWED_ACTIONS),
        ("denied_file_stems", DEFAULT_DENIED_FILE_STEMS),
        ("denied_names", DEFAULT_DENIED_NAMES),
        ("denied_contractions", DEFAULT_DENIED_CONTRACTIONS),
        ("allowed_short_names", DEFAULT_ALLOWED_SHORT_NAMES),
    )
    return {
        key: parse_word_list(section, p, key, default, errors)
        for key, default in defaults
    }

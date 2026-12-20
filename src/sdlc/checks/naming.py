"""Configurable multi-language S-I-D and A/HC/LC naming GATE."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-003, CLI:NFR-001

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Dict, List, Set

from sdlc.artifacts.symbols import FunctionSymbol, ParsedFileSymbols
from sdlc.checks.finding import CheckReport, get_finding_severity
from sdlc.checks.opinions.naming_rules import (
    check_identifier_casing,
    check_variable_names,
    find_verb_synonym_replacement,
    is_language_idiom_exempt,
)
from sdlc.checks.shape import find_shape_exemption
from sdlc.checks.shape.report import emit, get_allow_fix
from sdlc.config.schema import EngineConfig, NamingConfig

CAMEL_SPLIT_RE = re.compile(r"([a-z0-9])([A-Z])|([A-Z]+)([A-Z][a-z])")
SKIPPED_FUNC_NAMES = frozenset(
    {"init", "main", "constructor", "render", "setup", "teardown"}
)


def check_naming_conventions(
    root: Path,
    engine_config: EngineConfig,
    source_files: List[str],
    symbols_by_path: Dict[str, ParsedFileSymbols],
    report: CheckReport,
) -> None:
    """Enforce configurable S-I-D and A/HC/LC naming rules across all languages."""
    cfg = engine_config.opinions.naming
    if not cfg.enabled:
        return
    severity = get_finding_severity(cfg.severity)
    for rel in source_files:
        reason = find_shape_exemption(rel, cfg.allow)
        if reason is not None:
            report.add_info("naming-exempt", "naming suppressed: %s" % reason, rel)
            continue
        if cfg.check_file_stems:
            _check_file_stem(rel, cfg, severity, report)
        parsed = symbols_by_path.get(rel)
        if parsed is None:
            continue
        for symbol in parsed.functions:
            _check_symbol_naming(rel, symbol, parsed.language, cfg, severity, report)
        if cfg.check_variables_and_params:
            check_variable_names(
                rel,
                parsed.names,
                parsed.language,
                cfg,
                severity,
                report,
                split_identifier_words,
            )


def split_identifier_words(identifier: str) -> List[str]:
    """Split snake_case, camelCase, PascalCase, or kebab-case into lowercase words."""
    stripped = identifier.strip("_").replace("-", "_")
    if not stripped:
        return []
    spaced = CAMEL_SPLIT_RE.sub(
        lambda m: "%s_%s" % (m.group(1) or m.group(3), m.group(2) or m.group(4)),
        stripped,
    )
    return [part.lower() for part in spaced.split("_") if part]


def _check_file_stem(
    rel: str, cfg: NamingConfig, severity: str, report: CheckReport
) -> None:
    stem = os.path.splitext(os.path.basename(rel))[0].lower()
    if stem in {item.lower() for item in cfg.denied_file_stems}:
        emit(
            report,
            severity,
            "naming-file-stem",
            "Generic filename stem '%s' violates S-I-D; name the file for its responsibility."
            % stem,
            rel,
            _get_fix(rel, "rename the file for the one thing it does, not '%s'" % stem),
        )


def _check_symbol_naming(
    rel: str,
    symbol: FunctionSymbol,
    language: str,
    cfg: NamingConfig,
    severity: str,
    report: CheckReport,
) -> None:
    name = symbol.name
    if _is_dunder(name):
        return
    location = "%s:%d" % (rel, symbol.start_line)
    clean_name = name.lstrip("_")
    words = split_identifier_words(clean_name)
    if not words:
        return
    short_ok = {item.lower() for item in cfg.allowed_short_names}
    if clean_name.lower() in {item.lower() for item in cfg.denied_names}:
        emit(
            report,
            severity,
            "naming-denied",
            "Name '%s' is on naming.denied_names; use a descriptive A/HC/LC name."
            % name,
            location,
            _get_fix(location, "rename '%s' to action + subject" % name),
        )
        return
    _check_identifier_length(
        name, clean_name, short_ok, cfg, severity, location, report
    )
    if cfg.forbid_contractions:
        _check_contractions(name, words, short_ok, cfg, severity, location, report)
    if cfg.enforce_language_casing:
        _check_casing(name, symbol, language, severity, location, report)
    if cfg.forbid_context_duplication and symbol.owner:
        _check_context_duplication(
            name, symbol.owner, words, severity, location, report
        )
    _check_verb_naming(name, words, symbol, language, cfg, severity, location, report)


def _check_casing(
    name: str,
    symbol: FunctionSymbol,
    language: str,
    severity: str,
    location: str,
    report: CheckReport,
) -> None:
    casing_msg = check_identifier_casing(name, symbol.kind, language)
    if casing_msg:
        remedy = "rewrite '%s' in the casing %s asks for" % (name, language)
        emit(
            report,
            severity,
            "naming-casing",
            casing_msg,
            location,
            _get_fix(location, remedy),
        )


def _check_identifier_length(
    name: str,
    clean_name: str,
    short_ok: Set[str],
    cfg: NamingConfig,
    severity: str,
    location: str,
    report: CheckReport,
) -> None:
    if (
        len(clean_name) < cfg.min_identifier_length
        and clean_name.lower() not in short_ok
    ):
        emit(
            report,
            severity,
            "naming-length",
            "Name '%s' is shorter than %d characters (S-I-D)."
            % (name, cfg.min_identifier_length),
            location,
            _get_fix(location, "give '%s' a descriptive name" % name),
        )
    elif len(clean_name) > cfg.max_identifier_length:
        emit(
            report,
            severity,
            "naming-length",
            "Name '%s' exceeds %d characters (S-I-D Short)."
            % (name, cfg.max_identifier_length),
            location,
            _get_fix(location, "shorten '%s' to the essential words" % name),
        )


def _check_verb_naming(
    name: str,
    words: List[str],
    symbol: FunctionSymbol,
    language: str,
    cfg: NamingConfig,
    severity: str,
    location: str,
    report: CheckReport,
) -> None:
    if cfg.language_idiom_exemptions and is_language_idiom_exempt(symbol, language):
        return
    if cfg.enforce_bool_prefix and symbol.returns_bool:
        _check_bool_naming(name, words, cfg, severity, location, report)
        return
    if cfg.enforce_action_prefix:
        _check_action_prefix(name, words, language, cfg, severity, location, report)
    if cfg.one_verb_per_meaning:
        synonym = find_verb_synonym_replacement(words[0])
        if synonym is not None:
            emit(
                report,
                severity,
                "naming-verb-synonym",
                "Function '%s' uses '%s'; prefer canonical verb '%s' (one verb per meaning)."
                % (name, synonym[0], synonym[1]),
                location,
                _get_fix(
                    location, "rename '%s' to start with '%s'" % (name, synonym[1])
                ),
            )


def _check_contractions(
    name: str,
    words: List[str],
    short_ok: Set[str],
    cfg: NamingConfig,
    severity: str,
    location: str,
    report: CheckReport,
) -> None:
    denied = {item.lower() for item in cfg.denied_contractions} - short_ok
    hits = [word for word in words if word in denied]
    if hits:
        emit(
            report,
            severity,
            "naming-contraction",
            "Name '%s' uses contraction(s) %s; spell full words (S-I-D)."
            % (name, ", ".join(sorted(set(hits)))),
            location,
            _get_fix(
                location, "spell out %s in '%s'" % (", ".join(sorted(set(hits))), name)
            ),
        )


def _check_context_duplication(
    name: str,
    owner: str,
    words: List[str],
    severity: str,
    location: str,
    report: CheckReport,
) -> None:
    owner_words = split_identifier_words(owner)
    if owner_words and _has_word_subsequence(words, owner_words):
        emit(
            report,
            severity,
            "naming-context-dup",
            "Method '%s.%s' duplicates its enclosing context '%s'."
            % (owner, name, owner),
            location,
            _get_fix(
                location,
                "drop '%s' from '%s'; the class already says it" % (owner, name),
            ),
        )


def _check_bool_naming(
    name: str,
    words: List[str],
    cfg: NamingConfig,
    severity: str,
    location: str,
    report: CheckReport,
) -> None:
    prefixes = {item.lower() for item in cfg.bool_prefixes}
    suffixes = {item.lower() for item in cfg.bool_suffixes}
    if words[0] in prefixes or words[-1] in suffixes:
        return
    emit(
        report,
        severity,
        "naming-bool-prefix",
        "Boolean-returning '%s' should read as a question (%s_...)."
        % (name, "/".join(cfg.bool_prefixes[:5])),
        location,
        _get_fix(location, "rename '%s' with a prefix like is_/has_/can_" % name),
    )


def _check_action_prefix(
    name: str,
    words: List[str],
    language: str,
    cfg: NamingConfig,
    severity: str,
    location: str,
    report: CheckReport,
) -> None:
    clean = name.lstrip("_")
    if clean.lower() in SKIPPED_FUNC_NAMES:
        return
    if language == "js_ts" and clean and clean[0].isupper():
        return
    valid_starts = {item.lower() for item in cfg.allowed_actions} | {
        item.lower() for item in cfg.bool_prefixes
    }
    if words[0] not in valid_starts:
        emit(
            report,
            severity,
            "naming-action-prefix",
            "Function '%s' does not start with an A/HC/LC action verb (found '%s')."
            % (name, words[0]),
            location,
            _get_fix(
                location, "start '%s' with a verb like get_, create_ or check_" % name
            ),
        )


def _get_fix(location: str, remedy: str) -> str:
    """Build a naming fix: the remedy, or an allow entry for the file."""
    return get_allow_fix("naming", location.rsplit(":", 1)[0], remedy)


def _has_word_subsequence(words: List[str], target: List[str]) -> bool:
    span = len(target)
    if span == 0 or span > len(words):
        return False
    return any(
        words[idx : idx + span] == target for idx in range(len(words) - span + 1)
    )


def _is_dunder(name: str) -> bool:
    return name.startswith("__") and name.endswith("__") and len(name) > 4

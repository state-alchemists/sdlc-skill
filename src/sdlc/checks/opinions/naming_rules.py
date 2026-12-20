"""Language-specific naming idiom exemptions, casing rules, and verb-synonym checks."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-003

from __future__ import annotations

import re
from typing import Dict, Optional, Set, Tuple

from sdlc.artifacts.symbols import FunctionSymbol, NameSymbol
from sdlc.checks.finding import CheckReport
from sdlc.checks.shape.report import emit, get_allow_fix
from sdlc.config.schema import NamingConfig

LANGUAGE_IDIOM_FUNCTIONS: Dict[str, Set[str]] = {
    "go": {
        "string",
        "error",
        "len",
        "less",
        "swap",
        "read",
        "write",
        "close",
        "servehttp",
        "marshaljson",
        "unmarshaljson",
        "marshaltext",
        "unmarshaltext",
        "scan",
        "value",
        "unwrap",
        "is",
        "as",
    },
    "rust": {
        "fmt",
        "default",
        "clone",
        "eq",
        "ne",
        "cmp",
        "partial_cmp",
        "into",
        "from",
        "try_from",
        "try_into",
        "as_ref",
        "as_mut",
        "deref",
        "deref_mut",
        "drop",
        "next",
        "hash",
        "borrow",
        "borrow_mut",
        "index",
        "index_mut",
        "add",
        "sub",
    },
    "java_cs": {
        "tostring",
        "hashcode",
        "equals",
        "compareto",
        "valueof",
        "of",
        "builder",
        "dispose",
        "disposeasync",
        "gethashcode",
        "copy",
        "invoke",
    },
    "js_ts": {
        "tojson",
        "valueof",
        "tostring",
        "render",
        "setup",
        "teardown",
    },
}
VERB_SYNONYM_MAP: Dict[str, str] = {
    "fetch": "get",
    "retrieve": "get",
    "lookup": "get",
    "make": "create",
    "build": "create",
    "generate": "create",
    "drop": "remove",
    "discard": "remove",
    "prune": "remove",
}
SNAKE_CASE_RE = re.compile(r"^_?[a-z][a-z0-9_]*$")
CAMEL_OR_PASCAL_RE = re.compile(r"^_?[A-Za-z][A-Za-z0-9]*$")


def is_language_idiom_exempt(symbol: FunctionSymbol, language: str) -> bool:
    """True when `symbol` follows a standard idiom of `language` (exempt from verb rule)."""
    clean = symbol.name.lstrip("_")
    lower = clean.lower()
    if language == "python":
        if "property" in symbol.decorators:
            return True
    if language == "js_ts":
        if clean and clean[0].isupper():
            return True
        if lower.startswith("use") and len(clean) > 3 and clean[3].isupper():
            return True
        if lower.startswith("on") and len(clean) > 2 and clean[2].isupper():
            return True
    return lower in LANGUAGE_IDIOM_FUNCTIONS.get(language, set())


def check_identifier_casing(name: str, kind: str, language: str) -> Optional[str]:
    """Return a casing violation message if `name` breaks `language`'s casing idiom."""
    clean = name.lstrip("_")
    if not clean or kind == "class":
        return None
    if language in ("python", "rust"):
        if any(ch.isupper() for ch in clean) and not clean.isupper():
            return "%s '%s' should use snake_case in %s." % (
                kind.capitalize(),
                name,
                language,
            )
    elif language in ("js_ts", "go", "java_cs"):
        if "_" in clean and not clean.isupper():
            return "%s '%s' should use camelCase/PascalCase in %s." % (
                kind.capitalize(),
                name,
                language,
            )
    return None


def find_verb_synonym_replacement(first_word: str) -> Optional[Tuple[str, str]]:
    """Return `(used_verb, canonical_verb)` when `first_word` is a non-canonical synonym."""
    canonical = VERB_SYNONYM_MAP.get(first_word.lower())
    if canonical is None:
        return None
    return first_word.lower(), canonical


def check_variable_names(
    rel: str,
    names: list,
    language: str,
    cfg: NamingConfig,
    severity: str,
    report: CheckReport,
    split_words: object,
) -> None:
    """Apply S-I-D, contraction, and casing rules to class/parameter/variable names."""
    short_ok = {item.lower() for item in cfg.allowed_short_names}
    denied_names = {item.lower() for item in cfg.denied_names}
    denied_contractions = {item.lower() for item in cfg.denied_contractions} - short_ok
    seen: Set[str] = set()
    for sym in names:
        key = "%s:%s" % (sym.kind, sym.name)
        if key in seen:
            continue
        seen.add(key)
        clean = sym.name.lstrip("_")
        words = split_words(clean)  # type: ignore[operator]
        if not words:
            continue
        location = "%s:%d" % (rel, sym.start_line)
        if clean.lower() in denied_names:
            emit(
                report,
                severity,
                "naming-variable",
                "%s '%s' is vague (S-I-D); use a descriptive domain name."
                % (sym.kind.capitalize(), sym.name),
                location,
                get_allow_fix(
                    "naming", rel, "rename '%s' for what it holds" % sym.name
                ),
            )
            continue
        if cfg.forbid_contractions:
            hits = [w for w in words if w in denied_contractions]
            _report_contractions(rel, sym, hits, severity, location, report)
        if cfg.enforce_language_casing:
            _report_casing(rel, sym, language, severity, location, report)


def _report_contractions(rel, sym, hits, severity, location, report) -> None:
    if not hits:
        return
    spelled = ", ".join(sorted(set(hits)))
    emit(
        report,
        severity,
        "naming-contraction",
        "Name '%s' uses contraction(s) %s; spell full words (S-I-D)."
        % (sym.name, spelled),
        location,
        get_allow_fix("naming", rel, "spell out %s" % spelled),
    )


def _report_casing(rel, sym, language, severity, location, report) -> None:
    msg = check_identifier_casing(sym.name, sym.kind, language)
    if msg:
        remedy = "rename '%s' to the casing for %s" % (sym.name, language)
        emit(
            report,
            severity,
            "naming-casing",
            msg,
            location,
            get_allow_fix("naming", rel, remedy),
        )

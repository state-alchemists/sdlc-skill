"""Glossary naming: flag a name that uses a word the entity dictionary avoids."""

# SPEC: .sdlc/specs/glossary/spec.md
# IMPLEMENTS: GLOSS:REQ-001, GLOSS:REQ-002, GLOSS:REQ-004

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional, Set

from sdlc.artifacts.symbols import ParsedFileSymbols
from sdlc.checks.finding import CheckReport, get_finding_severity
from sdlc.checks.naming import split_identifier_words
from sdlc.checks.shape import find_shape_exemption
from sdlc.checks.shape.report import emit, get_allow_fix
from sdlc.config.schema import EngineConfig

GLOSSARY_RELATIVE_PATH = ".sdlc/requirements/entity-dictionary.md"
VOCABULARY_HEADING = "vocabulary"
ALIAS_SPLIT_PATTERN = re.compile(r"[,;/]")


def check_glossary_names(
    root: Path,
    engine_config: EngineConfig,
    source_files: List[str],
    symbols_by_path: Dict[str, ParsedFileSymbols],
    report: CheckReport,
) -> None:
    """Report every function or method name that uses an avoided vocabulary word."""
    naming = engine_config.naming
    if not naming.enabled:
        return
    dictionary = _read_dictionary(root)
    if dictionary is None:
        return
    avoided = parse_vocabulary(dictionary)
    if not avoided:
        return
    severity = get_finding_severity(naming.severity)
    for relative in source_files:
        if find_shape_exemption(relative, naming.allow) is not None:
            continue
        parsed = symbols_by_path.get(relative)
        if parsed is None:
            continue
        reported = set()
        for symbol in parsed.functions:
            _report_name(
                symbol.name,
                symbol.kind,
                symbol.owner,
                symbol.start_line,
                relative,
                avoided,
                severity,
                report,
                reported,
            )
        for name_symbol in parsed.names:
            _report_name(
                name_symbol.name,
                name_symbol.kind,
                "",
                name_symbol.start_line,
                relative,
                avoided,
                severity,
                report,
                reported,
            )


def parse_vocabulary(text: str) -> Dict[str, str]:
    """Return `avoided_word -> canonical term` from the `## Vocabulary` table."""
    avoided: Dict[str, str] = {}
    in_section = False
    columns: Optional[tuple] = None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            in_section = VOCABULARY_HEADING in stripped.lower()
            columns = None
            continue
        if not in_section or not stripped.startswith("|"):
            continue
        cells = [cell.strip().strip("`* ") for cell in stripped.strip("|").split("|")]
        if columns is None:
            lowered = [cell.lower() for cell in cells]
            if "use" in lowered and "not" in lowered:
                columns = (lowered.index("use"), lowered.index("not"))
            continue
        if _is_separator_row(cells) or len(cells) <= max(columns):
            continue
        canonical = cells[columns[0]]
        if not canonical:
            continue
        for alias in ALIAS_SPLIT_PATTERN.split(cells[columns[1]]):
            word = alias.strip().strip("`* ").lower()
            if word and " " not in word:
                avoided.setdefault(word, canonical)
    return avoided


def _report_name(
    name: str,
    kind: str,
    owner: str,
    start_line: int,
    relative: str,
    avoided: Dict[str, str],
    severity: str,
    report: CheckReport,
    reported: Set[str],
) -> None:
    """Emit one finding for the first avoided word in a name, once per file."""
    if name in reported:
        return
    for word in split_identifier_words(name):
        canonical = avoided.get(word)
        if canonical is None:
            continue
        reported.add(name)
        label = "%s.%s" % (owner, name) if owner else name
        emit(
            report,
            severity,
            "naming-glossary",
            "%s '%s' uses '%s'; the entity dictionary says '%s'."
            % (kind.capitalize(), label, word, canonical),
            "%s:%d" % (relative, start_line),
            "rename '%s' to use '%s' in place of '%s'" % (label, canonical, word),
        )
        return


def _read_dictionary(root: Path) -> Optional[str]:
    """Return the dictionary text, or None when the project has none."""
    path = Path(root) / GLOSSARY_RELATIVE_PATH
    if not path.is_file():
        return None
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def _is_separator_row(cells: List[str]) -> bool:
    """True for a Markdown table's `| --- | :--- |` line."""
    return bool(cells) and all(
        cell.replace(":", "").replace("-", "") == "" and "-" in cell for cell in cells
    )

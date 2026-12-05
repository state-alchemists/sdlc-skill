"""Parser for `.sdlc/rules.md` rule definitions and Enforcement rows."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-005, CLI:NFR-001

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import List

RULE_HEADING_PATTERN = re.compile(
    r"^###\s+(?:Override Process\s+[—-]\s+)?(RULE-\d+)\b(.*)$"
)
TABLE_ROW_PATTERN = re.compile(r"^\|\s*([^|]+?)\s*\|\s*(.+?)\s*\|$")


@dataclass(frozen=True)
class ProjectRule:
    rule_id: str
    title: str
    category: str
    statement: str
    enforcement: str
    line_number: int


def parse_rules_file(rules_path: Path) -> List[ProjectRule]:
    """Parse all `RULE-NNN` sections from `.sdlc/rules.md`."""
    if not rules_path.is_file():
        return []
    text = rules_path.read_text(encoding="utf-8")
    return parse_rules_text(text)


def parse_rules_text(text: str) -> List[ProjectRule]:
    """Parse `RULE-NNN` entries and their Markdown table fields from text."""
    rules: List[ProjectRule] = []
    current_id = ""
    current_title = ""
    current_line = 0
    fields = {}  # type: dict[str, str]

    for line_number, line in enumerate(text.splitlines(), 1):
        heading = RULE_HEADING_PATTERN.match(line.strip())
        if heading:
            if current_id:
                rules.append(
                    _build_rule(current_id, current_title, current_line, fields)
                )
            current_id = heading.group(1)
            current_title = heading.group(2).strip(" —-")
            current_line = line_number
            fields = {}
            continue
        if not current_id:
            continue
        if line.startswith("## "):
            rules.append(_build_rule(current_id, current_title, current_line, fields))
            current_id = ""
            fields = {}
            continue
        row = TABLE_ROW_PATTERN.match(line.strip())
        if row:
            key = row.group(1).strip().lower()
            value = row.group(2).strip()
            if key not in ("field", "-----") and not key.startswith("---"):
                fields[key] = value
    if current_id:
        rules.append(_build_rule(current_id, current_title, current_line, fields))
    return rules


def _build_rule(
    rule_id: str, title: str, line_number: int, fields: dict
) -> ProjectRule:
    return ProjectRule(
        rule_id=rule_id,
        title=title,
        category=fields.get("category", ""),
        statement=fields.get("statement", ""),
        enforcement=fields.get("enforcement", ""),
        line_number=line_number,
    )

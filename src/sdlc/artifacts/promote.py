"""Deterministic promotion of quickfix delta files into `spec.md`."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-007, CLI:NFR-001

from __future__ import annotations

import datetime
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

REQ_BULLET_PATTERN = re.compile(
    r"^-\s+`(REQ-[A-Z]?\d+)`(?:\s*\((AC-\d+)\))?:\s*(.+?)\s*$"
)
REMOVED_LINE_PATTERN = re.compile(
    r"^-\s+`(REQ-[A-Z]?\d+)`(?:\s*\((AC-\d+)\))?:\s*(?:REMOVED\s*(?:\([^)]*\))?\s*[—-]?\s*)?(.*)$"
)
PROMOTED_HEADER_PATTERN = re.compile(r"^(\*\*Promoted\*\*:\s*)(.+)$", re.MULTILINE)


@dataclass(frozen=True)
class DeltaChanges:
    added: List[str]
    modified: Dict[str, str]
    removed: Dict[str, str]


def parse_quickfix_delta(delta_text: str) -> DeltaChanges:
    """Extract ADDED, MODIFIED, and REMOVED requirement lines from a quickfix delta."""
    added: List[str] = []
    modified: Dict[str, str] = {}
    removed: Dict[str, str] = {}
    section = ""
    for line in delta_text.splitlines():
        stripped = line.strip()
        heading = _detect_delta_section(stripped)
        if heading is not None:
            section = heading
            continue
        if section == "added":
            if REQ_BULLET_PATTERN.match(stripped):
                added.append(stripped)
        elif section == "modified":
            match = REQ_BULLET_PATTERN.match(stripped)
            if match:
                modified[match.group(1)] = stripped
        elif section == "removed":
            match = REMOVED_LINE_PATTERN.match(stripped)
            if match:
                reason = match.group(3).strip() or "retired via quickfix"
                removed[match.group(1)] = reason
    return DeltaChanges(added=added, modified=modified, removed=removed)


def promote_quickfix_delta(
    delta_path: Path, today: str = "", archive: bool = True
) -> Tuple[bool, str]:
    """Promote `delta_path` into sibling `spec.md` without renumbering IDs."""
    if not delta_path.is_file():
        return False, "Quickfix delta not found: %s" % delta_path
    spec_path = delta_path.parent / "spec.md"
    if not spec_path.is_file():
        return False, "Sibling spec.md not found beside %s" % delta_path
    delta_text = delta_path.read_text(encoding="utf-8")
    changes = parse_quickfix_delta(delta_text)
    if not (changes.added or changes.modified or changes.removed):
        return False, "No ADDED, MODIFIED, or REMOVED requirements found in delta."
    date_str = today or datetime.date.today().isoformat()
    spec_text = spec_path.read_text(encoding="utf-8")
    updated_spec, summary = _apply_changes_to_spec(spec_text, changes, date_str)
    spec_path.write_text(updated_spec, encoding="utf-8")
    updated_delta = _mark_delta_promoted(delta_text)
    delta_path.write_text(updated_delta, encoding="utf-8")
    if archive:
        archive_dir = delta_path.parent / "archive"
        archive_dir.mkdir(parents=True, exist_ok=True)
        shutil.move(str(delta_path), str(archive_dir / delta_path.name))
    return True, summary


def _detect_delta_section(stripped_line: str) -> str | None:
    if not stripped_line.startswith("#"):
        return None
    lowered = stripped_line.lstrip("#").strip().lower()
    if lowered == "added":
        return "added"
    if lowered == "modified":
        return "modified"
    if lowered == "removed":
        return "removed"
    return ""


def _apply_changes_to_spec(
    spec_text: str, changes: DeltaChanges, date_str: str
) -> Tuple[str, str]:
    lines = spec_text.splitlines()
    out_lines: List[str] = []
    in_requirements = False
    added_inserted = False
    mod_count = 0
    rem_count = 0
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("## "):
            if in_requirements and changes.added and not added_inserted:
                _insert_before_trailing_blanks(out_lines, changes.added)
                added_inserted = True
            in_requirements = stripped.lower() == "## requirements"
            out_lines.append(line)
            continue
        if in_requirements:
            match = REQ_BULLET_PATTERN.match(stripped)
            if match:
                req_id = match.group(1)
                citation = " (%s)" % match.group(2) if match.group(2) else ""
                if req_id in changes.modified:
                    out_lines.append(changes.modified[req_id])
                    mod_count += 1
                    continue
                if req_id in changes.removed:
                    reason = changes.removed[req_id]
                    out_lines.append(
                        "- `%s`%s: REMOVED (%s) — %s"
                        % (req_id, citation, date_str, reason)
                    )
                    rem_count += 1
                    continue
        out_lines.append(line)
    if in_requirements and changes.added and not added_inserted:
        _insert_before_trailing_blanks(out_lines, changes.added)
    summary = "Promoted delta: %d added, %d modified, %d removed." % (
        len(changes.added),
        mod_count,
        rem_count,
    )
    return "\n".join(out_lines) + "\n", summary


def _insert_before_trailing_blanks(out_lines: List[str], new_lines: List[str]) -> None:
    blanks: List[str] = []
    while out_lines and out_lines[-1] == "":
        blanks.append(out_lines.pop())
    out_lines.extend(new_lines)
    out_lines.extend(reversed(blanks))


def _mark_delta_promoted(delta_text: str) -> str:
    if PROMOTED_HEADER_PATTERN.search(delta_text):
        return PROMOTED_HEADER_PATTERN.sub(r"\1yes", delta_text, count=1)
    return "**Promoted**: yes\n\n" + delta_text

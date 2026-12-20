"""Deterministic promotion of quickfix delta files into `spec.md`."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-007, CLI:NFR-001

from __future__ import annotations

import datetime
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# `- `REQ-003` (AC-001): text`, the form a spec holds and a short delta uses.
REQ_BULLET_PATTERN = re.compile(
    r"^-\s+`(REQ-[A-Z]?\d+)`(?:\s*\((AC-\d+)\))?:\s*(.+?)\s*$"
)
# `- `REQ-003` — now: "text"`, the form the shipped quickfix template uses.
DASH_ITEM_PATTERN = re.compile(
    r"^-\s+`([A-Z0-9]+-[A-Z]?\d+)`(?:\s*\((AC-\d+)\))?\s*[—–-]+\s*"
    r"(was|now|reason|updated expectation)\s*:\s*(.*?)\s*$"
)
TEST_ITEM_PATTERN = re.compile(r"^-\s+`((?:UT|IT|E2E|PBT)-[A-Z]?\d+)`:?\s*(.*?)\s*$")
REMOVED_LINE_PATTERN = re.compile(
    r"^-\s+`(REQ-[A-Z]?\d+)`(?:\s*\((AC-\d+)\))?:\s*(?:REMOVED\s*(?:\([^)]*\))?\s*[—-]?\s*)?(.*)$"
)
PROMOTED_HEADER_PATTERN = re.compile(r"^(\*\*Promoted\*\*:\s*)(.+)$", re.MULTILINE)
COVERS_PATTERN = re.compile(r"\s+[—–-]+\s+covers\s+(.*)$")
EXEMPT_HEADING = "## Requirements With No In-Code Verification"
REQUIREMENT_HEADINGS = ("## requirements", EXEMPT_HEADING.lower())


@dataclass
class DeltaChanges:
    added: List[str]
    # requirement ID -> (citation from the delta or None, new text)
    modified: Dict[str, Tuple[Optional[str], str]]
    removed: Dict[str, str]
    added_exempt: List[str] = field(default_factory=list)
    # (test ID, test name, requirement IDs it covers)
    added_tests: List[Tuple[str, str, str]] = field(default_factory=list)
    # IDs a person must edit: changed or removed tests, NFRs
    by_hand: List[str] = field(default_factory=list)


class PromoteError(ValueError):
    """A change the spec has no place for; nothing is written."""


def parse_quickfix_delta(delta_text: str) -> DeltaChanges:
    """Read the requirement and test changes from a quickfix delta, in either form."""
    changes = DeltaChanges(added=[], modified={}, removed={})
    part, action, exempt = "requirements", "", False
    for line in delta_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            part, action, exempt = _read_heading(stripped, part, action, exempt)
            continue
        if action and stripped.startswith("- `"):
            _read_item(changes, part, action, exempt, stripped)
    return changes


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
    if not (
        changes.added
        or changes.added_exempt
        or changes.modified
        or changes.removed
        or changes.added_tests
    ):
        return False, "No ADDED, MODIFIED, or REMOVED requirements found in delta."
    date_str = today or datetime.date.today().isoformat()
    try:
        updated_spec, summary = _apply_changes_to_spec(
            spec_path.read_text(encoding="utf-8"), changes, date_str
        )
    except PromoteError as error:
        return False, "Not promoted: %s; spec.md is unchanged." % error
    spec_path.write_text(updated_spec, encoding="utf-8")
    delta_path.write_text(_mark_delta_promoted(delta_text), encoding="utf-8")
    if archive:
        archive_dir = delta_path.parent / "archive"
        archive_dir.mkdir(parents=True, exist_ok=True)
        shutil.move(str(delta_path), str(archive_dir / delta_path.name))
    return True, summary


def _read_heading(
    stripped: str, part: str, action: str, exempt: bool
) -> Tuple[str, str, bool]:
    lowered = stripped.lstrip("#").strip().lower()
    if lowered in ("added", "modified", "removed"):
        return part, lowered, False
    if stripped.startswith("####") and action == "added":
        return part, action, lowered == EXEMPT_HEADING[3:].lower()
    if lowered.startswith("test delta"):
        return "tests", "", False
    if lowered.startswith("requirements delta"):
        return "requirements", "", False
    return part, "", False


def _read_item(changes, part, action, exempt, stripped) -> None:
    dash = DASH_ITEM_PATTERN.match(stripped)
    if part == "tests":
        test = TEST_ITEM_PATTERN.match(stripped)
        if test and action == "added" and not dash:
            covers = COVERS_PATTERN.search(test.group(2))
            name = test.group(2)[: covers.start()] if covers else test.group(2)
            requirements = covers.group(1) if covers else ""
            requirements = re.sub(r"\b[A-Z][A-Z0-9_-]*:(?=[A-Z]+-)", "", requirements)
            changes.added_tests.append((test.group(1), name.strip(" `"), requirements))
        elif test:
            changes.by_hand.append("%s (%s)" % (test.group(1), action))
        return
    if dash and dash.group(1).startswith("REQ-"):
        _read_dash_item(changes, action, dash)
        return
    bullet = REQ_BULLET_PATTERN.match(stripped)
    if action == "added" and bullet:
        (changes.added_exempt if exempt else changes.added).append(stripped)
    elif action == "modified" and bullet:
        changes.modified[bullet.group(1)] = (bullet.group(2), bullet.group(3))
    elif action == "removed":
        removed = REMOVED_LINE_PATTERN.match(stripped)
        if removed:
            reason = removed.group(3).strip() or "retired via quickfix"
            changes.removed[removed.group(1)] = reason
    elif dash or bullet is None:
        changes.by_hand.append(stripped.split("`")[1] + " (%s)" % action)


def _read_dash_item(changes: DeltaChanges, action: str, dash) -> None:
    requirement, citation, word, text = dash.groups()
    text = text.strip()
    if len(text) > 1 and text[0] == text[-1] == '"':
        text = text[1:-1]
    if action == "modified" and word == "now":
        changes.modified[requirement] = (citation, text)
    elif action == "removed":
        changes.removed[requirement] = text or "retired via quickfix"


def _apply_changes_to_spec(
    spec_text: str, changes: DeltaChanges, date_str: str
) -> Tuple[str, str]:
    lines = spec_text.splitlines()
    seen = set()
    out_lines: List[str] = []
    section = ""
    for line in lines + ["## "]:
        stripped = line.strip()
        if stripped.startswith("## "):
            if section == "## requirements" and changes.added:
                _insert_before_trailing_blanks(out_lines, changes.added)
            if section == EXEMPT_HEADING.lower() and changes.added_exempt:
                _insert_before_trailing_blanks(out_lines, changes.added_exempt)
                changes.added_exempt = []
            if section == "## requirements" and changes.added_exempt:
                if stripped.lower() != EXEMPT_HEADING.lower():
                    out_lines += [EXEMPT_HEADING, ""] + changes.added_exempt + [""]
                    changes.added_exempt = []
            section = stripped.lower()
            out_lines.append(line)
            continue
        match = REQ_BULLET_PATTERN.match(stripped)
        if section in REQUIREMENT_HEADINGS and match:
            line = _get_changed_line(match, changes, date_str)
            seen.add(match.group(1))
        out_lines.append(line)
    missing = sorted((set(changes.modified) | set(changes.removed)) - seen)
    if missing:
        raise PromoteError("%s not in spec.md" % ", ".join(missing))
    out_lines = _add_test_rows(out_lines[:-1], changes.added_tests)
    return "\n".join(out_lines) + "\n", _build_summary(changes)


def _get_changed_line(match, changes: DeltaChanges, date_str: str) -> str:
    requirement, citation = match.group(1), match.group(2)
    if requirement in changes.modified:
        new_citation, text = changes.modified[requirement]
        citation = new_citation or citation
        cited = " (%s)" % citation if citation else ""
        return "- `%s`%s: %s" % (requirement, cited, text)
    if requirement in changes.removed:
        cited = " (%s)" % citation if citation else ""
        reason = changes.removed[requirement]
        return "- `%s`%s: REMOVED (%s) — %s" % (requirement, cited, date_str, reason)
    return match.group(0)


def _add_test_rows(lines: List[str], tests: List[Tuple[str, str, str]]) -> List[str]:
    """Put each new row after the last Test Plan row of its kind, or the last row."""
    for test_id, name, requirements in tests:
        rows, header = _find_plan_rows(lines)
        if any(lines[i].split("|")[1].strip() == test_id for i in rows):
            continue
        if not rows:
            raise PromoteError("no Test Plan table to add %s to" % test_id)
        kind = test_id.split("-")[0] + "-"
        same = [i for i in rows if lines[i].split("|")[1].strip().startswith(kind)]
        position = (same or rows)[-1] + 1
        lines.insert(
            position, _build_row(lines[header[position]], test_id, name, requirements)
        )
    return lines


def _find_plan_rows(lines: List[str]) -> Tuple[List[int], Dict[int, int]]:
    """Return the Test Plan row indexes, and the header index over each insert point."""
    rows: List[int] = []
    header: Dict[int, int] = {}
    in_plan, current = False, -1
    for index, line in enumerate(lines):
        if line.startswith("## "):
            in_plan = line.strip().lower() == "## test plan"
            continue
        if not in_plan or not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if re.match(r"^(?:UT|IT|E2E|PBT)-", cells[0]):
            rows.append(index)
            header[index + 1] = current
        elif cells[0].lower() == "id":
            current = index
    return rows, header


def _build_row(header_line: str, test_id: str, name: str, requirements: str) -> str:
    cells = []
    for title in [cell.strip().lower() for cell in header_line.strip("|").split("|")]:
        if title == "id":
            cells.append(test_id)
        elif title.startswith("req"):
            cells.append(requirements)
        elif "test" in title:
            cells.append("`%s`" % name if name else "")
        else:
            cells.append("")
    return "| %s |" % " | ".join(cells)


def _build_summary(changes: DeltaChanges) -> str:
    summary = (
        "Promoted delta: %d added, %d modified, %d removed, %d test rows added."
        % (
            len(changes.added) + len(changes.added_exempt),
            len(changes.modified),
            len(changes.removed),
            len(changes.added_tests),
        )
    )
    if changes.by_hand:
        summary += " Edit by hand: %s." % ", ".join(changes.by_hand)
    return summary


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

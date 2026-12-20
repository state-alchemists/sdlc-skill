"""`sdlc spec new | delta | approve`: write spec files that are right by construction."""

# SPEC: .sdlc/specs/spec-verbs/spec.md
# IMPLEMENTS: SPECV:REQ-001, SPECV:REQ-002, SPECV:REQ-003, SPECV:REQ-004,
#   SPECV:REQ-005, SPECV:REQ-006, SPECV:REQ-007, SPECV:REQ-008, SPECV:REQ-009

from __future__ import annotations

import datetime
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sdlc.artifacts.keys import (
    create_feature_slug,
    get_claimed_keys,
    claim_feature_key,
    is_valid_feature_key,
)
from sdlc.config.loader import get_bundled_assets_root
from sdlc.spec_status import STATUS_LINE_PATTERN, read_spec_status

Outcome = Tuple[bool, str, Dict[str, Any]]

KEY_LINE_PATTERN = re.compile(r"^\*\*Feature Key:\*\*.*$", re.M)
PROMOTED_PLACEHOLDER = "{{yes — folded into spec.md / no — kept standalone}}"
PLACEHOLDER_PATTERN = re.compile(r"\{\{[^{}\n]*\}\}")
CODE_SPAN_PATTERN = re.compile(r"```.*?```|`[^`\n]*`", re.S)


def create_spec(
    root: Path,
    raw_slug: str,
    key: str,
    name: Optional[str] = None,
    dry_run: bool = False,
    spec_exists: bool = False,
) -> Outcome:
    """Claim `key` for the slug and write a draft `spec.md` from the spec template.

    Nothing is written when the spec exists, the key belongs to another slug, or
    `dry_run` is set. `spec_exists` lets the caller count a spec at a legacy path.
    """
    slug = create_feature_slug(raw_slug)
    spec_path = root / ".sdlc" / "specs" / slug / "spec.md"
    if not slug or not is_valid_feature_key(key):
        return _fail("Give a slug and a Feature Key matching [A-Z][A-Z0-9_-]*.")
    if spec_exists or spec_path.exists():
        return _fail(
            "A spec for '%s' exists; use `sdlc spec delta %s` to change it."
            % (slug, slug)
        )
    owner = get_claimed_keys(root).get(key)
    if owner not in (None, slug):
        return _fail("Feature Key '%s' is already claimed by '%s'." % (key, owner))
    title = name or slug.replace("-", " ").capitalize()
    template = _read_template(root, "spec.md")
    text = _apply_values(template, TODAY=_get_today(), KEY=key, FEATURE_NAME=title)
    text = _set_status_line(text, "draft")
    relative = spec_path.relative_to(root).as_posix()
    payload = {"slug": slug, "key": key, "path": relative, "dry_run": dry_run}
    if dry_run:
        return True, "would create: %s\nwould claim: %s" % (relative, key), payload
    claimed, message = claim_feature_key(root, key, slug)
    if not claimed:
        return _fail(message)
    spec_path.parent.mkdir(parents=True, exist_ok=True)
    spec_path.write_text(text, encoding="utf-8")
    return True, "created %s (draft, key %s)" % (relative, key), payload


def create_delta(
    root: Path,
    spec_path: Optional[Path],
    slug: str,
    key: str,
    next_req: str,
    dry_run: bool = False,
    now: Optional[datetime.datetime] = None,
) -> Outcome:
    """Write `quickfix-<UTC timestamp>.md` beside the spec and name the next REQ ID."""
    if spec_path is None:
        return _fail("No spec for '%s'; use `sdlc spec new %s`." % (slug, slug))
    moment = now or datetime.datetime.now(datetime.timezone.utc)
    delta_path = spec_path.parent / (
        "quickfix-%s.md" % moment.strftime("%Y-%m-%dT%H-%M-%SZ")
    )
    text = _read_template(root, "quickfix.md")
    text = text.replace(PROMOTED_PLACEHOLDER, "no — kept standalone")
    text = _apply_values(text, TODAY=_get_today(), KEY=key, slug=slug)
    relative = delta_path.relative_to(root).as_posix()
    payload = {
        "slug": slug,
        "key": key,
        "path": relative,
        "next_req": next_req,
        "dry_run": dry_run,
    }
    message = "%s %s\nnext free ID: %s" % (
        "would create:" if dry_run else "created",
        relative,
        next_req,
    )
    if not dry_run:
        if delta_path.exists():
            return _fail("%s exists; run the verb again in a second." % relative)
        delta_path.write_text(text, encoding="utf-8")
    return True, message, payload


def approve_spec(
    spec_path: Path, problems: List[str], identity: Dict[str, Any]
) -> Outcome:
    """Set `**Status:** approved <today>`, or refuse naming every problem.

    `identity` holds the project-relative `path`, the `slug` and the `key`,
    which every verb's JSON carries.
    """
    text = spec_path.read_text(encoding="utf-8")
    payload = dict(identity, problems=problems)
    status = read_spec_status(text)
    if (
        status["status_line"]
        and status["status"] == "approved"
        and not status["status_error"]
    ):
        return True, "already approved", payload
    problems = problems + find_placeholders(text) + find_imported_notes(text)
    payload["problems"] = problems
    if problems:
        return _fail("Not approved:\n  " + "\n  ".join(problems), payload)
    value = "approved %s" % _get_today()
    spec_path.write_text(_set_status_line(text, value), encoding="utf-8")
    return True, "approved: **Status:** %s" % value, payload


def find_placeholders(text: str) -> List[str]:
    """Name each line that still holds a `{{placeholder}}`.

    Code spans are quotations and do not count, except in the first cell of a
    `## Code Layout` row, where a path in backticks is the thing to fill in.
    """
    prose = CODE_SPAN_PATTERN.sub(lambda m: "\n" * m.group().count("\n"), text)
    layout_lines = _get_layout_path_lines(text)
    found = []
    for number, line in enumerate(prose.splitlines(), 1):
        names = PLACEHOLDER_PATTERN.findall(line)
        names += PLACEHOLDER_PATTERN.findall(layout_lines.get(number, ""))
        if names:
            found.append("line %d holds %s" % (number, ", ".join(names)))
    return found


def find_imported_notes(text: str) -> List[str]:
    """Name each `## Imported IDs` row whose Note the author has not cleared."""
    found = []
    in_table = False
    for line in text.splitlines():
        if line.startswith("## "):
            in_table = line.strip() == "## Imported IDs"
        elif in_table and line.lstrip().startswith("|"):
            cells = [
                cell.strip() for cell in re.split(r"(?<!\\)\|", line.strip())[1:-1]
            ]
            if len(cells) >= 3 and cells[0].startswith("REQ-") and cells[2]:
                found.append("%s still carries a Note: %s" % (cells[0], cells[2]))
    return found


def _set_status_line(text: str, value: str) -> str:
    """Set the `**Status:**` line, adding it under the Feature Key line when missing."""
    line = "**Status:** %s" % value
    if STATUS_LINE_PATTERN.search(text):
        return STATUS_LINE_PATTERN.sub(line, text, count=1)
    return KEY_LINE_PATTERN.sub(lambda m: m.group(0) + "\n" + line, text, count=1)


def _fail(message: str, payload: Optional[Dict[str, Any]] = None) -> Outcome:
    return False, message, payload or {}


def _get_today() -> str:
    return datetime.date.today().isoformat()


def _apply_values(text: str, **values: str) -> str:
    for name, value in values.items():
        text = text.replace("{{%s}}" % name, value)
    return text


def _read_template(root: Path, name: str) -> str:
    """Read the project's copy of a template, else the one shipped in the package."""
    project_copy = root / ".sdlc" / "templates" / name
    if project_copy.is_file():
        return project_copy.read_text(encoding="utf-8")
    return (get_bundled_assets_root() / "templates" / name).read_text(encoding="utf-8")


def _get_layout_path_lines(text: str) -> Dict[int, str]:
    """Map line number to the first cell of each row of the `## Code Layout` table."""
    cells: Dict[int, str] = {}
    in_section = in_fence = False
    for number, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        elif in_fence:
            continue
        elif line.startswith("#"):
            in_section = line.lstrip("#").strip().lower() == "code layout"
        elif in_section and line.lstrip().startswith("|"):
            cells[number] = line.strip().strip("|").split("|")[0]
    return cells

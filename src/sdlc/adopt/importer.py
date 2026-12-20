"""`sdlc adopt import <kind>`: one draft spec per foreign spec, or the legacy layout moved."""

# SPEC: .sdlc/specs/adopt-import/spec.md
# IMPLEMENTS: IMPORT:REQ-003, IMPORT:REQ-007, IMPORT:REQ-009, IMPORT:REQ-010

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sdlc.adopt.kiro import parse_kiro_spec
from sdlc.adopt.legacy import move_legacy_artifacts
from sdlc.adopt.model import ImportedSpec
from sdlc.adopt.openspec import parse_openspec_spec
from sdlc.adopt.render import build_imported_spec_text
from sdlc.adopt.speckit import parse_speckit_spec
from sdlc.artifacts.keys import create_feature_slug, get_claimed_keys
from sdlc.artifacts.spec_verbs import create_spec
from sdlc.status.foreign import find_foreign_layouts
from sdlc.traceability.base import Report
from sdlc.traceability.config import load_config

Outcome = Tuple[bool, str, Dict[str, Any]]
KINDS = ("kiro", "speckit", "openspec", "legacy")
# kind -> (marker file of one source spec, its parser)
FOREIGN_KINDS = {
    "kiro": ("requirements.md", parse_kiro_spec),
    "speckit": ("spec.md", parse_speckit_spec),
    "openspec": ("spec.md", parse_openspec_spec),
}
NUMBER_PREFIX_PATTERN = re.compile(r"^\d+-")


def import_project(
    root: Path, kind: str, path: Optional[str], dry_run: bool = False
) -> Outcome:
    """Import the specs of one foreign `kind`, or move the legacy layout."""
    if kind == "legacy":
        return move_legacy_artifacts(root, dry_run)
    marker, parse = FOREIGN_KINDS[kind]
    config = load_config(str(root), Report())
    layouts = find_foreign_layouts(str(root), config)
    done: List[Dict[str, Any]] = []
    skipped: List[str] = []
    for item in layouts:
        if item["kind"] != kind or not _is_selected(item["path"], path):
            continue
        source = "%s/%s" % (item["path"], marker)
        text = (root / source).read_text(encoding="utf-8", errors="replace")
        outcome = _write_one(root, parse(text, source), item["path"], dry_run)
        if outcome[0]:
            done.append(outcome[2])
        else:
            skipped.append("%s: %s" % (source, outcome[1]))
    payload = {"kind": kind, "imported": done, "skipped": skipped, "dry_run": dry_run}
    if not done and not skipped:
        return False, "No %s spec found to import." % kind, payload
    # A skipped source fails the run; the drafts written beside it are kept.
    return not skipped, _build_message(payload), payload


def _is_selected(layout_path: str, path: Optional[str]) -> bool:
    if not path:
        return True
    wanted = path.strip("/").replace("\\", "/")
    return layout_path == wanted or wanted.startswith(layout_path + "/")


def _write_one(
    root: Path, spec: ImportedSpec, layout_path: str, dry_run: bool
) -> Outcome:
    if not spec.requirements:
        return False, "no requirements found", {}
    slug = create_feature_slug(
        NUMBER_PREFIX_PATTERN.sub("", layout_path.split("/")[-1])
    )
    key = _find_free_key(root, slug)
    relative = ".sdlc/specs/%s/spec.md" % slug
    notes = sum(1 for item in spec.requirements if item.note)
    summary = {
        "slug": slug,
        "key": key,
        "path": relative,
        "source": spec.source,
        "requirements": len(spec.requirements),
        "notes": notes,
        "plan_rows": len(spec.plan_rows),
    }
    ok, message, _ = create_spec(root, slug, key, spec.name, dry_run)
    if not ok:
        return False, message, {}
    if not dry_run:
        skeleton = (root / relative).read_text(encoding="utf-8")
        text = build_imported_spec_text(skeleton, spec)
        (root / relative).write_text(text, encoding="utf-8")
    return True, message, summary


def _find_free_key(root: Path, slug: str) -> str:
    """Return a Feature Key from the slug's initials, made unique with a digit."""
    words = [word for word in slug.split("-") if word]
    base = (
        "".join(word[0] for word in words).upper()
        if len(words) > 1
        else slug[:4].upper()
    )
    base = re.sub(r"[^A-Z0-9]", "", base) or "SPEC"
    if not base[0].isalpha():
        base = "S" + base
    claimed = get_claimed_keys(root)
    candidate, number = base, 2
    while claimed.get(candidate, slug) != slug:
        candidate = "%s%d" % (base, number)
        number += 1
    return candidate


def _build_message(payload: Dict[str, Any]) -> str:
    verb = "would create" if payload["dry_run"] else "created"
    lines = [
        "%s %s (draft, key %s) from %s: %d requirements, %d to fix, %d plan rows"
        % (
            verb,
            item["path"],
            item["key"],
            item["source"],
            item["requirements"],
            item["notes"],
            item["plan_rows"],
        )
        for item in payload["imported"]
    ]
    lines += ["skipped %s" % text for text in payload["skipped"]]
    return "\n".join(lines)

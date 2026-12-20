"""`sdlc adopt import legacy`: move this tool's old layout to the canonical paths."""

# SPEC: .sdlc/specs/adopt-import/spec.md
# IMPLEMENTS: IMPORT:REQ-008

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple

from sdlc.status.foreign import find_foreign_layouts, get_sdlc_legacy_artifacts
from sdlc.traceability.base import Report, read_file_text
from sdlc.traceability.config import load_config
from sdlc.traceability.patterns import (
    CORROBORATED_LEGACY_STEERING_NAMES,
    LEGACY_SCHEME_REFERENCE_PATTERN,
    UNAMBIGUOUS_LEGACY_STEERING_NAMES,
)

Outcome = Tuple[bool, str, Dict[str, Any]]


def move_legacy_artifacts(root: Path, dry_run: bool = False) -> Outcome:
    """Move each legacy artifact to its canonical path, or refuse and move nothing."""
    config = load_config(str(root), Report())
    moves: List[Tuple[str, str]] = []
    for label, legacy_path, canonical_path in get_sdlc_legacy_artifacts(
        str(root), config
    ):
        moves += _list_moves(root, label, legacy_path, canonical_path)
    taken = [target for _, target in moves if (root / target).exists()]
    payload: Dict[str, Any] = {
        "kind": "legacy",
        "moves": [{"from": a, "to": b} for a, b in moves],
        "dry_run": dry_run,
    }
    if not moves:
        return (
            False,
            "No legacy artifact found to move." + _get_import_hint(root, config),
            payload,
        )
    if taken:
        message = "Not moved: %s already exist; nothing was changed." % ", ".join(taken)
        return False, message, payload
    lines = [
        "%s %s -> %s" % ("would move" if dry_run else "moved", a, b) for a, b in moves
    ]
    if not dry_run:
        use_git = _is_tracked_repository(root)
        for source, target in moves:
            _move_one(root, source, target, use_git)
    return True, "\n".join(lines), payload


def _get_import_hint(root: Path, config: Dict[str, Any]) -> str:
    """Name the import for specs another tool wrote, which are imported, not moved."""
    commands = {
        "kiro": " Run `sdlc adopt import kiro` for its specs.",
        "speckit": " Run `sdlc adopt import speckit` for its specs.",
        "openspec": " Run `sdlc adopt import openspec` for its specs.",
    }
    kinds = {item["kind"] for item in find_foreign_layouts(str(root), config)}
    return "".join(commands[kind] for kind in sorted(kinds) if kind in commands)


def _list_moves(
    root: Path, label: str, legacy_path: str, canonical_path: str
) -> List[Tuple[str, str]]:
    """Return `(from, to)` pairs: whole directories, or the steering files of `docs/`."""
    if label != "steering docs":
        return [(legacy_path, canonical_path)]
    moves = []
    for name in sorted(os.listdir(str(root / legacy_path))):
        if _is_steering_file(root, legacy_path, name):
            moves.append(
                ("%s/%s" % (legacy_path, name), "%s/%s" % (canonical_path, name))
            )
    return moves


def _is_steering_file(root: Path, directory: str, name: str) -> bool:
    if name in UNAMBIGUOUS_LEGACY_STEERING_NAMES:
        return True
    if name in CORROBORATED_LEGACY_STEERING_NAMES:
        text = read_file_text(str(root / directory / name))
        return bool(text and LEGACY_SCHEME_REFERENCE_PATTERN.search(text))
    return False


def _is_tracked_repository(root: Path) -> bool:
    done = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--is-inside-work-tree"],
        capture_output=True,
        text=True,
    )
    return done.returncode == 0 and done.stdout.strip() == "true"


def _move_one(root: Path, source: str, target: str, use_git: bool) -> None:
    (root / target).parent.mkdir(parents=True, exist_ok=True)
    if use_git:
        done = subprocess.run(
            ["git", "-C", str(root), "mv", source, target],
            capture_output=True,
            text=True,
        )
        if done.returncode == 0:
            return
    shutil.move(str(root / source), str(root / target))

"""The Foreign layouts table: specs that live outside `.sdlc/`, found by content."""

# SPEC: .sdlc/specs/project-status/spec.md
# IMPLEMENTS: STATUS:REQ-003, IMPORT:REQ-007

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, Iterator, List, Set, Tuple

from sdlc.artifacts.imported_from import get_imported_sources
from sdlc.traceability.config import get_legacy_artifacts
from sdlc.traceability.patterns import LEGACY_SPEC_NAMES

KIND_KIRO = "kiro"
KIND_SPECKIT = "speckit"
KIND_OPENSPEC = "openspec"
KIND_LEGACY = "sdlc-legacy"
SPECKIT_MARKER_DIRECTORY = ".specify"
# (label, legacy path, canonical path)
Artifact = Tuple[str, str, str]


def find_foreign_layouts(root: str, config: Dict[str, Any]) -> List[Dict[str, str]]:
    """Return `{"kind", "path"}` for each foreign spec location, sorted by path.

    A directory name alone proves nothing, so each kind needs its marker file
    (Kiro, OpenSpec) or marker directory (Spec Kit). `specs/<name>/spec.md` is
    Spec Kit's only beside `.specify/`; elsewhere it stays `sdlc-legacy`.
    """
    imported = get_imported_sources(Path(root))
    found = []
    found += _list_children(root, ".kiro/specs", "requirements.md", KIND_KIRO, imported)
    found += _list_children(root, "openspec/specs", "spec.md", KIND_OPENSPEC, imported)
    has_speckit = os.path.isdir(os.path.join(root, SPECKIT_MARKER_DIRECTORY))
    if has_speckit:
        found += _list_children(root, "specs", "spec.md", KIND_SPECKIT, imported)
    for _, legacy_path, _ in get_sdlc_legacy_artifacts(root, config):
        found.append({"kind": KIND_LEGACY, "path": legacy_path})
    return sorted(found, key=lambda item: (item["path"], item["kind"]))


def get_sdlc_legacy_artifacts(root: str, config: Dict[str, Any]) -> Iterator[Artifact]:
    """Yield the legacy artifacts, minus the `specs/<slug>/` folders Spec Kit owns.

    Beside `.specify/`, a folder holding `spec.md` is Spec Kit's and is imported;
    a folder with only `requirements.md` or `design.md` is still legacy, by slug.
    """
    is_speckit = os.path.isdir(os.path.join(root, SPECKIT_MARKER_DIRECTORY))
    for label, legacy_path, canonical_path in get_legacy_artifacts(root, config):
        if not (is_speckit and legacy_path == "specs"):
            yield label, legacy_path, canonical_path
            continue
        for name in sorted(os.listdir(os.path.join(root, "specs"))):
            folder = os.path.join(root, "specs", name)
            names = set(os.listdir(folder)) if os.path.isdir(folder) else set()
            if names & LEGACY_SPEC_NAMES and "spec.md" not in names:
                yield label, "specs/" + name, os.path.join(".sdlc", "specs", name)


def _list_children(
    root: str, base: str, marker_name: str, kind: str, imported: Set[str]
) -> List[Dict[str, str]]:
    """List `base/<name>` for each child directory holding `marker_name`.

    A directory whose marker file an `adopt import` already turned into a spec
    is left out: it is no longer a foreign layout.
    """
    base_path = os.path.join(root, *base.split("/"))
    if not os.path.isdir(base_path):
        return []
    return [
        {"kind": kind, "path": "%s/%s" % (base, name)}
        for name in sorted(os.listdir(base_path))
        if os.path.isfile(os.path.join(base_path, name, marker_name))
        and "%s/%s/%s" % (base, name, marker_name) not in imported
    ]

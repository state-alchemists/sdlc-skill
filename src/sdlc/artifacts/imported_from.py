"""Which foreign source files an imported spec names, so detection can skip them."""

# SPEC: .sdlc/specs/adopt-import/spec.md
# IMPLEMENTS: IMPORT:REQ-007

from __future__ import annotations

import re
from pathlib import Path
from typing import Set

IMPORTED_FROM_PATTERN = re.compile(
    r"^\*\*Imported from:\*\*\s*(\S.*?)\s*$", re.MULTILINE
)


def get_imported_sources(root: Path) -> Set[str]:
    """Return the project-relative source path each `**Imported from:**` line names."""
    sources: Set[str] = set()
    specs = root / ".sdlc" / "specs"
    if not specs.is_dir():
        return sources
    for spec_file in specs.glob("*/spec.md"):
        try:
            text = spec_file.read_text(encoding="utf-8")
        except OSError:
            continue
        sources.update(IMPORTED_FROM_PATTERN.findall(text))
    return sources

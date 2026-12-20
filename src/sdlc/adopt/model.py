"""What an importer reads from a foreign spec, before it becomes an SDLC spec."""

# SPEC: .sdlc/specs/adopt-import/spec.md
# IMPLEMENTS: IMPORT:REQ-004, IMPORT:REQ-005, IMPORT:NFR-001

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Tuple

SHALL_PATTERN = re.compile(r"\bSHALL\b")


@dataclass
class ImportedRequirement:
    text: str
    original: str
    note: str = ""


@dataclass
class ImportedSpec:
    name: str
    source: str
    background: List[Tuple[str, str]] = field(default_factory=list)
    requirements: List[ImportedRequirement] = field(default_factory=list)
    # (indexes into `requirements` the scenario covers, scenario text) per test-plan row.
    plan_rows: List[Tuple[Tuple[int, ...], str]] = field(default_factory=list)


def get_shall_note(text: str) -> str:
    """Name what the author must fix when a requirement holds other than one SHALL."""
    count = len(SHALL_PATTERN.findall(text))
    if count == 0:
        return "no SHALL: rewrite"
    if count > 1:
        return "%d SHALLs: split" % count
    return ""


def build_requirement(text: str, original: str) -> ImportedRequirement:
    """Return a requirement whose note says if it is not one SHALL."""
    flat = " ".join(text.split())
    return ImportedRequirement(flat, original, get_shall_note(flat))


def build_flat_text(text: str) -> str:
    """Join wrapped lines into one line and drop markdown emphasis."""
    return " ".join(text.replace("**", "").split())

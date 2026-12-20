"""What `sdlc init` needs to know about a tree: has it source, and what would it write."""

# SPEC: .sdlc/specs/init-baseline/spec.md
# IMPLEMENTS: INITB:REQ-004, INITB:REQ-005, INITB:NFR-001

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable, List

from sdlc.artifacts.symbols.types import (
    GO_EXTS,
    JAVA_CS_EXTS,
    JAVASCRIPT_EXTS,
    PYTHON_EXTS,
    RUST_EXTS,
)

SOURCE_EXTENSIONS = PYTHON_EXTS | JAVASCRIPT_EXTS | GO_EXTS | RUST_EXTS | JAVA_CS_EXTS


def has_source_files(root: Path, skip_directories: Iterable[str]) -> bool:
    """Whether `root` holds a source file outside the skipped directories.

    Only names are read: a file counts by its extension, never by its contents.
    """
    skipped = set(skip_directories)
    for _, subdirectories, filenames in os.walk(str(root)):
        subdirectories[:] = [name for name in subdirectories if name not in skipped]
        for filename in filenames:
            if os.path.splitext(filename)[1].lower() in SOURCE_EXTENSIONS:
                return True
    return False


def build_dry_run_lines(paths: Iterable[str]) -> List[str]:
    """The `init --dry-run` listing: a heading, then one indented path per line."""
    return ["would create:"] + ["  %s" % path for path in paths]

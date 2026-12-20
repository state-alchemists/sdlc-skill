"""The one rule for which directories belong to the project being scanned."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-001, CLI:NFR-001

from __future__ import annotations

import os
from typing import Iterable, List

GIT_ENTRY_NAME = ".git"


def is_nested_checkout(directory_path: str) -> bool:
    """True when `directory_path` holds its own `.git` entry.

    A `.git` directory marks a nested repository; a `.git` FILE marks a git
    worktree or a submodule. Either way the files inside belong to another
    checkout, not to the project being scanned. Ask it only about directories
    BELOW the scan root: the root's own `.git` is the project itself.
    """
    return os.path.lexists(os.path.join(directory_path, GIT_ENTRY_NAME))


def remove_nested_checkouts(parent_path: str, names: Iterable[str]) -> List[str]:
    """Return the subdirectory `names` of `parent_path` that are not nested checkouts.

    Meant for pruning an `os.walk` in place: `dirnames[:] = remove_nested_checkouts(
    current, dirnames)`.
    """
    return [
        name
        for name in names
        if not is_nested_checkout(os.path.join(parent_path, name))
    ]

"""Resolving a `shape.allow` or `naming.allow` entry to its stated reason."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002

from __future__ import annotations

import fnmatch
import os
from typing import Dict, Optional


def find_shape_exemption(relative_path: str, allow: Dict[str, str]) -> Optional[str]:
    """Return the exemption reason when `relative_path` matches an allow glob, else None."""
    normalised = relative_path.replace("\\", "/")
    basename = os.path.basename(normalised)
    for pattern, reason in allow.items():
        if fnmatch.fnmatch(normalised, pattern) or fnmatch.fnmatch(basename, pattern):
            return reason
    return None

"""The lines `sdlc init --dry-run` prints."""

# SPEC: .sdlc/specs/init-baseline/spec.md
# IMPLEMENTS: INITB:REQ-005

from __future__ import annotations

from typing import Iterable, List


def build_dry_run_lines(paths: Iterable[str]) -> List[str]:
    """The `init --dry-run` listing: a heading, then one indented path per line."""
    return ["would create:"] + ["  %s" % path for path in paths]

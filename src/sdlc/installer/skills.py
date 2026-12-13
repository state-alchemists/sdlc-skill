"""The skill directories this package ships, wherever the package is being run.

The skills live inside the package (`src/sdlc/skills/`) rather than at the
repository root, so a wheel carries them and an installed `sdlc install` reads
the same files a checkout does. This module is the one place that knows where.
"""

# SPEC: .sdlc/specs/install-command/spec.md
# IMPLEMENTS: INSTALL:REQ-005

from __future__ import annotations

from pathlib import Path
from typing import Tuple

SKILLS_DIRECTORY = Path(__file__).resolve().parent.parent / "skills"


def list_shipped_skills() -> Tuple[Path, ...]:
    """Every `sdlc-*` skill directory this package ships, by name."""
    if not SKILLS_DIRECTORY.is_dir():
        return ()
    return tuple(
        sorted(
            (
                entry
                for entry in SKILLS_DIRECTORY.iterdir()
                if entry.is_dir() and entry.name.startswith("sdlc-")
            ),
            key=lambda entry: entry.name,
        )
    )


def list_shipped_skill_names() -> Tuple[str, ...]:
    """The names of the skills this package ships."""
    return tuple(skill.name for skill in list_shipped_skills())

"""The skill directories this package ships, wherever the package is being run.

The skills live inside the package (`src/sdlc/skills/`) rather than at the
repository root, so a wheel carries them and an installed `sdlc install` reads
the same files a checkout does. This module is the one place that knows where.
"""

# SPEC: .sdlc/specs/install-command/spec.md
# IMPLEMENTS: INSTALL:REQ-005, INSTALL:REQ-008

from __future__ import annotations

from pathlib import Path
from typing import Tuple

SKILLS_DIRECTORY = Path(__file__).resolve().parent.parent / "skills"

# The router skill is named plainly `sdlc`, outside the `sdlc-*` prefix. A user
# may have their own skill by that name, so the installer marks the copy it
# writes and treats an unmarked `sdlc` directory as the user's (RULE-005).
ROUTER_SKILL_NAME = "sdlc"
OWNERSHIP_MARKER = ".zrb-sdlc-skill"


def is_in_skill_namespace(name: str) -> bool:
    """Whether *name* is one this package may ship: `sdlc` or `sdlc-*`."""
    return name == ROUTER_SKILL_NAME or name.startswith("sdlc-")


def list_shipped_skills() -> Tuple[Path, ...]:
    """Every skill directory this package ships (`sdlc`, `sdlc-*`), by name."""
    if not SKILLS_DIRECTORY.is_dir():
        return ()
    return tuple(
        sorted(
            (
                entry
                for entry in SKILLS_DIRECTORY.iterdir()
                if entry.is_dir() and is_in_skill_namespace(entry.name)
            ),
            key=lambda entry: entry.name,
        )
    )


def list_shipped_skill_names() -> Tuple[str, ...]:
    """The names of the skills this package ships."""
    return tuple(skill.name for skill in list_shipped_skills())


def mark_router_copy(destination: Path, dry_run: bool) -> None:
    """Write the ownership marker into an installed `sdlc` copy, so it stays ours."""
    if dry_run or destination.name != ROUTER_SKILL_NAME:
        return
    (destination / OWNERSHIP_MARKER).write_text(
        "Installed by zrb-sdlc-skill; `sdlc install` may replace or remove this copy.\n",
        encoding="utf-8",
    )

"""Every harness this package installs into, and the names it owns inside one.

The table is data, not code: a harness is one id and the directory its skills
are read from, so adding one is a line rather than a branch. Directories are
written under `~` and expanded against the running user's home, which is what
makes the installer testable — a test points `HOME` at a throwaway directory.
"""

# SPEC: .sdlc/specs/installer/spec.md
# IMPLEMENTS: INST:REQ-001, INST:REQ-002, INSTALL:REQ-009

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, Optional, Tuple

HARNESS_DIRECTORIES: Dict[str, str] = {
    "zrb": "~/.zrb/skills",
    "claude": "~/.claude/skills",
    "agents": "~/.agents/skills",
    "codex": "~/.codex/skills",
    "opencode": "~/.config/opencode/skills",
    "windsurf": "~/.windsurf/skills",
    "github-copilot": "~/.copilot/skills",
    "gemini": "~/.gemini/skills",
    "amazon-q": "~/.amazonq/skills",
    "cline": "~/.cline/skills",
    "codebuddy": "~/.codebuddy/skills",
    "continue": "~/.continue/skills",
    "crush": "~/.crush/skills",
    "factory": "~/.factory/skills",
    "iflow": "~/.iflow/skills",
    "junie": "~/.junie/skills",
    "kilocode": "~/.kilocode/skills",
    "kiro": "~/.kiro/skills",
    "lingma": "~/.lingma/skills",
    "pi": "~/.pi/skills",
    "qoder": "~/.qoder/skills",
    "qwen": "~/.qwen/skills",
    "roocode": "~/.roo/skills",
    "antigravity": "~/.agent/skills",
    "bob": "~/.bob/skills",
    "costrict": "~/.cospec/skills",
    "forgecode": "~/.forge/skills",
    "kimi": "~/.kimi/skills",
    "trae": "~/.trae/skills",
    "vibe": "~/.vibe/skills",
    "auggie": "~/.augment/skills",
}

# Ordered for `--harness all` and for the help text, which lists ids in a stable
# order rather than a dict's insertion order.
HARNESS_IDS: Tuple[str, ...] = tuple(HARNESS_DIRECTORIES)

# Skills an earlier version shipped and this one does not. They are removed on
# upgrade because they still answer their old slash command against paths that
# no longer exist.
RETIRED_SKILLS: Tuple[str, ...] = (
    "sdlc-requirements",
    "sdlc-architect",
    "sdlc-document",
    "sdlc-migrate",
    "sdlc-quickfix",  # now a delta in `sdlc-spec`
    "sdlc-tend",  # now the maintain mode of `sdlc-map`
)

# Directories an earlier version wrote to. An upgrade leaves a full copy there,
# where a harness reading both ends up with two copies of every skill.
SUPERSEDED_DIRECTORIES: Tuple[str, ...] = (
    "~/.opencode/skills",  # now ~/.config/opencode/skills
    "~/.github/skills",  # now ~/.copilot/skills
    "~/.cursor/skills",  # Cursor reads skills per project, not from home
)


def resolve_home_path(path: str) -> Path:
    """`~/.claude/skills` as an absolute path for the user the installer runs as."""
    return Path(os.path.expanduser(path))


def is_known_harness(harness_id: str) -> bool:
    """Whether this package has a skills directory for *harness_id*."""
    return harness_id in HARNESS_DIRECTORIES


def read_harness_directory(harness_id: str) -> Optional[Path]:
    """The skills directory of *harness_id*, or None when the id is not known."""
    location = HARNESS_DIRECTORIES.get(harness_id)
    return resolve_home_path(location) if location else None


def detect_harnesses() -> Tuple[str, ...]:
    """The harnesses whose own directory exists, in the order this table lists them.

    A harness home is the parent of its skills directory, so `~/.claude/skills`
    is a target only when `~/.claude` is already there: a machine that never ran
    the tool does not get a skills directory invented for it.
    """
    found = []
    for harness_id in HARNESS_IDS:
        directory = read_harness_directory(harness_id)
        if directory is not None and directory.parent.is_dir():
            found.append(harness_id)
    return tuple(found)

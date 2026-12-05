"""`AnyAgentRunner` contract, recursion guard, and runner selection."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-008, CLI:REQ-009, CLI:NFR-001

from __future__ import annotations

import abc
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple

SDLC_DEPTH_ENV = "SDLC_DEPTH"


@dataclass(frozen=True)
class AgentRequest:
    prompt: str
    working_dir: Path
    deny_paths: Tuple[str, ...] = ()
    fresh_session: bool = True
    read_only: bool = False
    model: Optional[str] = None
    session_label: str = "sdlc"


@dataclass(frozen=True)
class AgentResult:
    exit_code: int
    output: str
    runner_name: str
    provenance: str

    def is_ok(self) -> bool:
        return self.exit_code == 0


class AnyAgentRunner(abc.ABC):
    """Abstract interface for invoking a coding or review agent headlessly."""

    @abc.abstractmethod
    def get_name(self) -> str:
        """Return the stable runner identifier."""

    @abc.abstractmethod
    def run(self, request: AgentRequest) -> AgentResult:
        """Execute `request` and return structured output and provenance."""


def get_recursion_depth() -> int:
    """Return current nested agent invocation depth from `SDLC_DEPTH`."""
    raw = os.environ.get(SDLC_DEPTH_ENV, "0").strip()
    try:
        value = int(raw)
        return max(0, value)
    except ValueError:
        return 0


def is_recursion_blocked(max_depth: int, allow_nested: bool = False) -> bool:
    """Whether spawning another agent would exceed `max_depth`."""
    if allow_nested:
        return False
    return get_recursion_depth() >= max_depth

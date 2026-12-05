"""Subprocess headless runner for `claude -p`, `codex exec`, `zrb chat`, and `agy`."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-008, CLI:REQ-009, CLI:NFR-001

from __future__ import annotations

import os
import shutil
import subprocess
import uuid
from typing import List

from sdlc.agents.any_runner import (
    AgentRequest,
    AgentResult,
    AnyAgentRunner,
    SDLC_DEPTH_ENV,
    get_recursion_depth,
)


def create_agent_runner(preference: str = "auto") -> AnyAgentRunner:
    """Resolve `preference` (`auto`, `zrb`, `claude`, `codex`, `agy`) to a subprocess runner."""
    if preference in ("zrb", "claude", "codex", "agy"):
        return SubprocessAgentRunner(preference)
    if preference == "auto":
        for candidate in ("zrb", "claude", "codex", "agy"):
            if shutil.which(candidate):
                return SubprocessAgentRunner(candidate)
        return SubprocessAgentRunner("claude")
    raise ValueError(
        "Unknown agent runner '%s'; expected auto, zrb, claude, codex, or agy."
        % preference
    )


class SubprocessAgentRunner(AnyAgentRunner):
    """Invoke an external headless coding-agent CLI with `SDLC_DEPTH` tracking."""

    def __init__(self, binary: str = "claude") -> None:
        self._binary = binary

    def get_name(self) -> str:
        return self._binary

    def run(self, request: AgentRequest) -> AgentResult:
        resolved = shutil.which(self._binary)
        if not resolved:
            return AgentResult(
                exit_code=2,
                output="Agent CLI '%s' not found on PATH." % self._binary,
                runner_name=self._binary,
                provenance="unavailable",
            )
        cmd = _build_cli_command(self._binary, resolved, request)
        env = dict(os.environ)
        env[SDLC_DEPTH_ENV] = str(get_recursion_depth() + 1)
        completed = subprocess.run(
            cmd,
            cwd=str(request.working_dir),
            env=env,
            capture_output=True,
            text=True,
        )
        combined = (completed.stdout or "").strip()
        if completed.stderr:
            stderr_clean = completed.stderr.strip()
            combined = (combined + "\n" + stderr_clean).strip() if combined else stderr_clean
        provenance = (
            "fresh-isolated-%s" % self._binary
            if request.fresh_session
            else self._binary
        )
        return AgentResult(
            exit_code=completed.returncode,
            output=combined,
            runner_name=self._binary,
            provenance=provenance,
        )


def _build_cli_command(
    binary: str, resolved_path: str, request: AgentRequest
) -> List[str]:
    if binary == "claude":
        cmd = [resolved_path, "-p", request.prompt]
        if request.fresh_session:
            cmd.append("--no-session-persistence")
        if request.model:
            cmd.extend(["--model", request.model])
        return cmd
    if binary == "codex":
        cmd = [resolved_path, "exec", request.prompt]
        if request.read_only:
            cmd.extend(["--sandbox", "read-only"])
        return cmd
    if binary == "zrb":
        session_name = "%s-%s" % (request.session_label, uuid.uuid4().hex[:8])
        cmd = [
            resolved_path,
            "chat",
            "--message",
            request.prompt,
            "--interactive",
            "false",
            "--sandbox",
            "true",
            "--session",
            session_name,
        ]
        if request.model:
            cmd.extend(["--model", request.model])
        return cmd
    return [resolved_path, request.prompt]

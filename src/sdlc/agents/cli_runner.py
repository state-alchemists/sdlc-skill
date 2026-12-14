"""Subprocess headless runner for `claude -p`, `codex exec`, `zrb chat`, and `agy`."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-008, CLI:REQ-009, CLI:NFR-001

from __future__ import annotations

import os
import selectors
import shutil
import signal
import subprocess
import time
import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from sdlc.agents.any_runner import (
    AgentRequest,
    AgentResult,
    AnyAgentRunner,
    SDLC_DEPTH_ENV,
    get_recursion_depth,
)

DEFAULT_AGENT_IDLE_SECONDS = 300
AGENT_IDLE_ENV = "SDLC_AGENT_IDLE_TIMEOUT"
AGENT_TIMEOUT_EXIT_CODE = 124
MAX_ARGV_PROMPT_CHARS = 32000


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
        cmd, stdin_text = _build_cli_command(self._binary, resolved, request)
        env = dict(os.environ)
        env[SDLC_DEPTH_ENV] = str(get_recursion_depth() + 1)
        outcome = _run_command(cmd, request.working_dir, env, stdin_text=stdin_text)
        if outcome.timed_out:
            return AgentResult(
                exit_code=AGENT_TIMEOUT_EXIT_CODE,
                output=_describe_idle_stop(self._binary, outcome.idle_seconds),
                runner_name=self._binary,
                provenance="timeout",
            )
        return AgentResult(
            exit_code=outcome.exit_code,
            output=outcome.output,
            runner_name=self._binary,
            provenance=_get_provenance(self._binary, request.fresh_session),
        )


@dataclass(frozen=True)
class CommandOutcome:
    """What one agent command produced, including whether it ran out of time."""

    exit_code: int
    output: str
    timed_out: bool = False
    idle_seconds: int = 0


def describe_agent_idle_seconds() -> int:
    """Return how long an agent may stay silent, from `SDLC_AGENT_IDLE_TIMEOUT` when set."""
    raw_text = os.environ.get(AGENT_IDLE_ENV, "").strip()
    if not raw_text:
        return DEFAULT_AGENT_IDLE_SECONDS
    try:
        return max(1, int(raw_text))
    except ValueError:
        return DEFAULT_AGENT_IDLE_SECONDS


def _run_command(
    cmd: List[str],
    working_dir: Any,
    env: Dict[str, str],
    stdin_text: Optional[str] = None,
) -> CommandOutcome:
    """Run one agent command and stop it once it has printed nothing for too long."""
    idle_seconds = describe_agent_idle_seconds()
    process = subprocess.Popen(
        cmd,
        cwd=str(working_dir),
        env=env,
        stdin=subprocess.PIPE if stdin_text is not None else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    if stdin_text is not None and process.stdin is not None:
        try:
            process.stdin.write(stdin_text.encode("utf-8"))
        except BrokenPipeError:
            pass
        finally:
            process.stdin.close()
    stdout_bytes, stderr_bytes, is_idle = _read_until_silence(process, idle_seconds)
    if is_idle:
        _stop_process_group(process)
    process.wait()
    for stream in (process.stdout, process.stderr):
        if stream is not None:
            stream.close()
    exit_code = AGENT_TIMEOUT_EXIT_CODE if is_idle else process.returncode
    return CommandOutcome(
        exit_code=exit_code,
        output=_get_combined_output(_decode(stdout_bytes), _decode(stderr_bytes)),
        timed_out=is_idle,
        idle_seconds=idle_seconds,
    )


def _read_until_silence(process: Any, idle_seconds: int) -> Tuple[bytes, bytes, bool]:
    """Read both pipes until they close, or until the agent has been quiet past its budget."""
    stdout_fd = process.stdout.fileno()
    stderr_fd = process.stderr.fileno()
    buffers = {stdout_fd: bytearray(), stderr_fd: bytearray()}
    selector = selectors.DefaultSelector()
    selector.register(stdout_fd, selectors.EVENT_READ)
    selector.register(stderr_fd, selectors.EVENT_READ)
    last_output = time.monotonic()
    while selector.get_map():
        remaining = idle_seconds - (time.monotonic() - last_output)
        events = selector.select(timeout=max(0.0, min(remaining, 1.0)))
        for key, _ in events:
            chunk = os.read(key.fd, 65536)
            if not chunk:
                selector.unregister(key.fd)
                continue
            buffers[key.fd].extend(chunk)
            last_output = time.monotonic()
        expired = not events and (time.monotonic() - last_output) >= idle_seconds
        # Look once more before giving up: output that landed while this process
        # was off the CPU is still an agent that was working, not one that wedged.
        if expired and not selector.select(timeout=0):
            selector.close()
            return bytes(buffers[stdout_fd]), bytes(buffers[stderr_fd]), True
    selector.close()
    return bytes(buffers[stdout_fd]), bytes(buffers[stderr_fd]), False


def _stop_process_group(process: Any) -> None:
    """Kill the agent and everything it spawned, so a stopped reviewer stops writing."""
    try:
        os.killpg(os.getpgid(process.pid), signal.SIGKILL)
    except (AttributeError, OSError):
        process.kill()


def _decode(chunk: bytes) -> str:
    """Decode one stream, replacing what is not valid UTF-8 rather than raising."""
    return chunk.decode("utf-8", "replace")


def _get_combined_output(stdout: Any, stderr: Any) -> str:
    """Return stdout and stderr as one trimmed block."""
    combined = (stdout or "").strip()
    if not stderr:
        return combined
    stderr_clean = stderr.strip()
    return (combined + "\n" + stderr_clean).strip() if combined else stderr_clean


def _describe_idle_stop(binary: str, idle_seconds: int) -> str:
    """Return the sentence a reviewer that went quiet leaves behind."""
    return (
        "Agent CLI '%s' printed nothing for %d seconds and was stopped. "
        "Choose the reviewer deliberately with --runner <zrb|claude|codex|agy>, "
        "or raise the budget with %s." % (binary, idle_seconds, AGENT_IDLE_ENV)
    )


def _get_provenance(binary: str, fresh_session: bool) -> str:
    """Name where a reviewer came from, so the verdict can tell fresh from reused."""
    if fresh_session:
        return "fresh-isolated-%s" % binary
    return binary


def _build_cli_command(
    binary: str, resolved_path: str, request: AgentRequest
) -> Tuple[List[str], Optional[str]]:
    use_stdin = len(request.prompt) > MAX_ARGV_PROMPT_CHARS
    if binary == "claude":
        cmd = [resolved_path, "-p", "-" if use_stdin else request.prompt]
        if request.fresh_session:
            cmd.append("--no-session-persistence")
        if request.read_only:
            cmd.extend(["--disallowedTools", "Write,Edit,MultiEdit,NotebookEdit"])
        if request.model:
            cmd.extend(["--model", request.model])
        return cmd, (request.prompt if use_stdin else None)
    if binary == "codex":
        cmd = [resolved_path, "exec", "-" if use_stdin else request.prompt]
        if request.read_only:
            cmd.extend(["--sandbox", "read-only"])
        return cmd, (request.prompt if use_stdin else None)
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
        return cmd, None
    return [resolved_path, request.prompt], None

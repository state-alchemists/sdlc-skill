#!/usr/bin/env python3
"""Agent runner: a silent agent is stopped, an agent that keeps talking is not."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# COVERS: CLI:REQ-009, CLI:UT-017, CLI:UT-018

from __future__ import annotations

import os
import signal
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from harness import run_cases
from sdlc.agents.any_runner import AgentRequest
from sdlc.agents.cli_runner import (
    DEFAULT_AGENT_IDLE_SECONDS,
    SubprocessAgentRunner,
    describe_agent_idle_seconds,
)


def case_an_agent_that_stays_silent_is_stopped_at_its_idle_budget():
    """An agent printing nothing for the budget is killed and reported, not waited on."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        bin_dir = root / "bin"
        bin_dir.mkdir()
        _install_stub(bin_dir, "sleep 30\n")
        with _apply_agent_environment(bin_dir, idle_seconds=1):
            started = time.monotonic()
            result = SubprocessAgentRunner("agy").run(
                AgentRequest(prompt="review this", working_dir=root)
            )
            elapsed = time.monotonic() - started
        assert result.exit_code == 124, result
        assert result.provenance == "timeout", result.provenance
        assert "printed nothing for 1" in result.output, result.output
        assert elapsed < 10, "the runner waited %.1fs on a silent agent" % elapsed


def case_an_agent_that_keeps_printing_outlives_its_idle_budget():
    """Output resets the clock: a slow agent that keeps talking is never cut."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        bin_dir = root / "bin"
        bin_dir.mkdir()
        _install_stub(
            bin_dir,
            'i=0\nwhile [ $i -lt 12 ]; do echo "line $i"; i=$((i+1)); sleep 0.5; done\n'
            "echo finished\n",
        )
        # The budget is many times the print gap, so a loaded machine that delays
        # one line cannot make a talking agent look silent.
        with _apply_agent_environment(bin_dir, idle_seconds=5):
            started = time.monotonic()
            result = SubprocessAgentRunner("agy").run(
                AgentRequest(prompt="review this", working_dir=root)
            )
            elapsed = time.monotonic() - started
        assert result.exit_code == 0, result
        assert result.provenance == "fresh-isolated-agy", result.provenance
        assert result.output.endswith("finished"), result.output
        assert elapsed > 5.2, "the run ended in %.1fs, inside its budget" % elapsed


def case_a_stopped_agent_takes_its_children_with_it():
    """The kill reaches the whole process group, so a spawned tool is gone after it."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        bin_dir = root / "bin"
        bin_dir.mkdir()
        # The stub records its background child's pid before it reports `started`,
        # so no timing decides whether the child is known.
        _install_stub(
            bin_dir, "sleep 60 &\necho $! > child.pid\ntouch started\nsleep 60\n"
        )
        child = 0
        try:
            # The budget leaves the stub time to start on a loaded machine.
            with _apply_agent_environment(bin_dir, idle_seconds=4):
                SubprocessAgentRunner("agy").run(
                    AgentRequest(prompt="review this", working_dir=root)
                )
            assert (root / "started").exists(), "the stub never ran: nothing proved"
            child = int((root / "child.pid").read_text())
            assert _is_gone(child), "a grandchild outlived the process-group kill"
        finally:
            if child and not _is_gone(child, patience=0):
                os.kill(child, signal.SIGKILL)


def _is_gone(pid, patience=3.0):
    """True once `pid` no longer exists; the kill is asynchronous, so wait for it."""
    deadline = time.monotonic() + patience
    while True:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.05)


def case_the_idle_budget_is_read_from_the_environment():
    """`SDLC_AGENT_IDLE_TIMEOUT` sets the budget; unset or unusable falls back to the default."""
    assert DEFAULT_AGENT_IDLE_SECONDS == 300, DEFAULT_AGENT_IDLE_SECONDS
    with _apply_agent_environment(None, idle_seconds=7):
        assert describe_agent_idle_seconds() == 7
    with _apply_agent_environment(None, idle_seconds="soon"):
        assert describe_agent_idle_seconds() == DEFAULT_AGENT_IDLE_SECONDS


def _install_stub(bin_dir, body):
    """Write an executable `agy` stub that runs `body` under `sh`."""
    stub = bin_dir / "agy"
    stub.write_text("#!/bin/sh\n" + body, encoding="utf-8")
    stub.chmod(0o755)


@contextmanager
def _apply_agent_environment(bin_dir, idle_seconds):
    """Put the stub first on PATH and pin the idle budget, then restore both."""
    previous = dict(os.environ)
    if bin_dir is not None:
        os.environ["PATH"] = "%s%s%s" % (
            bin_dir,
            os.pathsep,
            os.environ.get("PATH", ""),
        )
    os.environ["SDLC_AGENT_IDLE_TIMEOUT"] = str(idle_seconds)
    try:
        yield
    finally:
        os.environ.clear()
        os.environ.update(previous)


if __name__ == "__main__":
    sys.exit(run_cases(globals()))

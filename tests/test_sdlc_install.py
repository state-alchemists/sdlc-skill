#!/usr/bin/env python3
"""Tests for `sdlc install`: the shipped skills, the harness table, and the dry run."""

# SPEC: .sdlc/specs/install-command/spec.md
# COVERS: INSTALL:REQ-001, INSTALL:REQ-002, INSTALL:REQ-003, INSTALL:REQ-004, INSTALL:REQ-005, INSTALL:REQ-006, INSTALL:REQ-007, INSTALL:REQ-008, INSTALL:NFR-001, INSTALL:IT-001, INSTALL:IT-002, INSTALL:IT-003, INSTALL:IT-004, INSTALL:IT-005, INSTALL:IT-006, INSTALL:IT-007, INSTALL:IT-008, INSTALL:REQ-009, INSTALL:IT-009

from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.cli.app import main
from sdlc.installer.registry import HARNESS_IDS
from sdlc.installer.skills import (
    OWNERSHIP_MARKER,
    SKILLS_DIRECTORY,
    list_shipped_skills,
)


def case_install_copies_every_shipped_skill():
    """Each shipped skill lands in the harness directory with its SKILL.md."""
    with tempfile.TemporaryDirectory() as home:
        with _home(home):
            _make_harness_home("claude")
            code, output = _run(["install", "--harness", "claude"])
        target = Path(home) / ".claude" / "skills"
        assert code == 0, output
        shipped = [skill.name for skill in list_shipped_skills()]
        assert shipped, "the package ships no skills"
        for name in shipped:
            assert (target / name / "SKILL.md").is_file(), name
        assert str(SKILLS_DIRECTORY).endswith("src/sdlc/skills"), SKILLS_DIRECTORY


def case_install_all_names_every_harness_once():
    """`--harness all` targets every known harness, and a repeated id installs once."""
    with tempfile.TemporaryDirectory() as home:
        with _home(home):
            code, output = _run(["install", "--dry-run", "--harness", "all,all"])
        targets = [line for line in output.splitlines() if "Target: " in line]
        assert code == 0, output
        assert len(targets) == len(HARNESS_IDS), (len(targets), len(HARNESS_IDS))


def case_list_names_the_harnesses_and_writes_nothing():
    """`--list` prints every id and touches no directory."""
    with tempfile.TemporaryDirectory() as home:
        with _home(home):
            code, output = _run(["install", "--list"])
        assert code == 0, output
        for harness_id in HARNESS_IDS:
            assert harness_id in output, harness_id
        assert not (Path(home) / ".claude").exists()


def case_unknown_harness_exits_two_without_writing():
    """A name the table does not know is refused before anything is created."""
    with tempfile.TemporaryDirectory() as home:
        with _home(home):
            _make_harness_home("claude")
            code, output = _run(["install", "--harness", "claude,nosuch"])
        assert code == 2, (code, output)
        assert "Unknown harness: nosuch" in output, output
        assert not (Path(home) / ".claude" / "skills").exists()


def case_dry_run_prints_the_work_and_changes_nothing():
    """Every action is printed under [dry-run], and the target stays absent."""
    with tempfile.TemporaryDirectory() as home:
        with _home(home):
            code, output = _run(["install", "--dry-run", "--harness", "windsurf"])
        assert code == 0, output
        assert "[dry-run] mkdir -p" in output, output
        assert "[dry-run] cp -R" in output, output
        assert not (Path(home) / ".windsurf").exists()


def case_uninstall_removes_only_ours():
    """A user's own sdlc-* skill survives the removal of the shipped ones."""
    with tempfile.TemporaryDirectory() as home:
        target = Path(home) / ".claude" / "skills"
        (target / "sdlc-deploy").mkdir(parents=True)
        with _home(home):
            _run(["install", "--harness", "claude"])
            code, output = _run(["install", "--harness", "claude", "--uninstall"])
        assert code == 0, output
        assert not (target / "sdlc-plan").exists()
        assert (target / "sdlc-deploy").is_dir()


def case_an_upgrade_removes_the_merged_quickfix_and_tend_skills():
    """IT-009: `sdlc-quickfix` and `sdlc-tend` leave on upgrade; a user's own skills stay."""
    with tempfile.TemporaryDirectory() as home:
        target = Path(home) / ".claude" / "skills"
        for name in ("sdlc-quickfix", "sdlc-tend", "sdlc-deploy"):
            (target / name).mkdir(parents=True)
            (target / name / "SKILL.md").write_text("old\n", encoding="utf-8")
        with _home(home):
            code, output = _run(["install", "--harness", "claude"])
        assert code == 0, output
        assert not (target / "sdlc-quickfix").exists(), "quickfix was left behind"
        assert not (target / "sdlc-tend").exists(), "tend was left behind"
        assert "removed sdlc-quickfix (no longer shipped)" in output, output
        assert "removed sdlc-tend (no longer shipped)" in output, output
        assert (target / "sdlc-deploy").is_dir(), "a user's own skill was removed"
        for kept in ("sdlc-spec", "sdlc-map"):
            assert (target / kept / "SKILL.md").is_file(), kept


def case_install_keeps_a_users_own_sdlc_skill():
    """An `sdlc` folder without our marker is the user's: never replaced or removed."""
    with tempfile.TemporaryDirectory() as home:
        router = Path(home) / ".claude" / "skills" / "sdlc"
        router.mkdir(parents=True)
        (router / "SKILL.md").write_text("mine\n", encoding="utf-8")
        with _home(home):
            code, output = _run(["install", "--harness", "claude"])
            assert code == 0, output
            assert (router / "SKILL.md").read_text(encoding="utf-8") == "mine\n"
            assert not (router / OWNERSHIP_MARKER).exists(), "marked a user's skill"
            assert "kept sdlc (not ours" in output, output
            _run(["install", "--harness", "claude", "--uninstall"])
        assert (router / "SKILL.md").is_file(), "uninstall removed a user's skill"


def case_install_marks_replaces_and_removes_its_router():
    """Our `sdlc` copy carries the marker, so reinstall replaces it and uninstall removes it."""
    with tempfile.TemporaryDirectory() as home:
        router = Path(home) / ".claude" / "skills" / "sdlc"
        with _home(home):
            _run(["install", "--harness", "claude"])
            assert (
                router / OWNERSHIP_MARKER
            ).is_file(), "installed router has no marker"
            (router / "SKILL.md").write_text("stale\n", encoding="utf-8")
            _run(["install", "--harness", "claude"])
            assert "name: sdlc\n" in (router / "SKILL.md").read_text(encoding="utf-8")
            _run(["install", "--harness", "claude", "--uninstall"])
        assert not router.exists(), "uninstall left our router behind"


def case_package_ships_its_skills_in_the_wheel():
    """The skills live inside the package, so an installed command finds them."""
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "skills/*/SKILL.md" in pyproject, pyproject
    assert (REPO_ROOT / "src" / "sdlc" / "skills").is_dir()
    assert not (REPO_ROOT / "skills").exists()


def _make_harness_home(harness_id):
    """Create a harness's own home inside the active `$HOME`, which auto-detection reads."""
    from sdlc.installer.registry import read_harness_directory

    directory = read_harness_directory(harness_id)
    assert directory is not None
    directory.parent.mkdir(parents=True, exist_ok=True)


@contextlib.contextmanager
def _home(path):
    """Run with *path* as the home the harness table expands against."""
    previous = os.environ.get("HOME")
    os.environ["HOME"] = str(path)
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = previous


def _run(arguments):
    """Run the CLI in this process and return its exit code and printed output."""
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        code = main(list(arguments))
    return code, buffer.getvalue()


if __name__ == "__main__":
    sys.exit(run_cases(globals()))

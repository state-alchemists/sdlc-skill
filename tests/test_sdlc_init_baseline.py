#!/usr/bin/env python3
"""Tests for the shape baseline that `sdlc init` records, and `init --dry-run`."""

# SPEC: .sdlc/specs/init-baseline/spec.md
# COVERS: INITB:REQ-001..005, INITB:NFR-001, INITB:UT-001..006

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.artifacts.init_baseline import has_source_files
from sdlc.cli.app import main

BIG_FUNCTION = "def big():\n%s    return x1\n" % "".join(
    "    x%d = %d\n" % (n, n) for n in range(60)
)
RATCHET = ".sdlc/ratchet.json"


def make_project(with_code=True):
    root = Path(tempfile.mkdtemp())
    if with_code:
        write(root, "src/big.py", BIG_FUNCTION)
    return root


def write(root, relative_path, text):
    path = Path(root) / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def run_init(root, *arguments):
    """Run `sdlc init`; return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(["init", "--root", str(root), *arguments])
        except SystemExit as error:  # the parser rejected the command
            code = error.code
    return code, out.getvalue(), err.getvalue()


def read_counts(root):
    return json.loads((Path(root) / RATCHET).read_text(encoding="utf-8"))["counts"]


def case_init_records_a_baseline_for_existing_code():
    """UT-001: first init in a project with code writes what `ratchet update` writes."""
    root = make_project()
    code, out, err = run_init(root)
    assert code == 0, (out, err)
    assert read_counts(root) == {"function-length": 1}, read_counts(root)
    assert "ratchet update" in out and "function-length" in out, out
    as_json = make_project()
    code, out, err = run_init(as_json, "--json")
    payload = json.loads(out)
    assert payload["baseline"] == {"function-length": 1}, payload
    assert payload["baseline_note"] == "", payload


def case_init_writes_no_baseline_while_errors_remain():
    """UT-002: an error after the scaffolding means no baseline, and the note says why."""
    root = make_project()
    write(
        root,
        ".sdlc/specs/odd/spec.md",
        "# Feature Spec: Odd\n\n**Feature Key:** ODD\n**Status:** bogus\n",
    )
    code, out, err = run_init(root)
    assert not (root / RATCHET).exists(), "no baseline while an error remains"
    assert "sdlc ratchet update" in out, out
    payload = json.loads(run_init(make_project(), "--json")[1])
    assert payload["baseline_note"] == "", payload
    flagged = json.loads(run_init(root, "--json")[1])
    assert "sdlc ratchet update" in flagged["baseline_note"], flagged
    assert flagged["baseline"] is None, flagged


def case_no_baseline_flag_skips_it():
    """UT-003: `--no-baseline` writes no ratchet file."""
    root = make_project()
    code, out, err = run_init(root, "--no-baseline")
    assert code == 0, (out, err)
    assert not (root / RATCHET).exists()
    assert (root / ".sdlc" / "config.json").is_file(), "the scaffolding still ran"


def case_an_existing_baseline_or_an_empty_project_is_left_alone():
    """UT-004: a ratchet file stays byte for byte; no source files, no baseline."""
    root = make_project()
    kept = '{"counts": {"file-length": 7}}\n'
    write(root, RATCHET, kept)
    run_init(root)
    assert (root / RATCHET).read_text(encoding="utf-8") == kept
    empty = make_project(with_code=False)
    run_init(empty)
    assert not (empty / RATCHET).exists()
    again = make_project()
    run_init(again)
    first = (again / RATCHET).read_bytes()
    run_init(again)
    assert (again / RATCHET).read_bytes() == first, "a second init changes nothing"


def case_dry_run_prints_would_create():
    """UT-005: the list of paths, no `copied=N`, and nothing on disk."""
    root = make_project()
    code, out, err = run_init(root, "--dry-run")
    assert code == 0, (out, err)
    lines = out.splitlines()
    assert lines[0] == "would create:", lines
    assert "  .sdlc/CONVENTIONS.md" in lines, lines
    assert "  .sdlc/ratchet.json" in lines, lines
    assert "copied=" not in out, out
    assert not (root / ".sdlc").exists(), "a dry run writes nothing"
    quiet = run_init(root, "--dry-run", "--no-baseline")[1]
    assert ".sdlc/ratchet.json" not in quiet, quiet


def case_source_detection_reads_names_only():
    """UT-006: extensions and directory names decide; contents are never opened."""
    root = make_project(with_code=False)
    unreadable = write(root, "src/locked.go", "package x\n")
    os.chmod(str(unreadable), 0)
    try:
        assert has_source_files(root, ["node_modules"]) is True
    finally:
        os.chmod(str(unreadable), 0o644)
    write(root, "node_modules/dep/index.js", "1\n")
    shutil.rmtree(str(root / "src"))
    assert has_source_files(root, ["node_modules"]) is False
    write(root, "notes.txt", "hello\n")
    assert has_source_files(root, ["node_modules"]) is False


raise SystemExit(run_cases(globals()))

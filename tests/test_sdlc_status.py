#!/usr/bin/env python3
"""Tests for `sdlc status`: state, facts, foreign layouts, next step."""

# SPEC: .sdlc/specs/project-status/spec.md
# COVERS: STATUS:REQ-001..010, STATUS:UT-001..008, STATUS:IT-001..005

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.cli.app import main

FIXTURES = REPO_ROOT / "tests" / "fixtures" / "foreign"
SPEC = (
    "# Feature Spec: Demo\n\n**Feature Key:** DEMO\n%s\n## Requirements\n\n"
    "- `REQ-001`: The system SHALL do one.\n\n## Test Plan\n\n| ID | Req |\n"
    "|----|-----|\n| UT-001 | REQ-001 |\n"
)
SOURCE = "# SPEC: .sdlc/specs/demo/spec.md\n# IMPLEMENTS: DEMO:REQ-001\n"
TEST = "# COVERS: DEMO:REQ-001, DEMO:UT-001\n"


def write(root, relative_path, text):
    path = Path(root) / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def copy_fixture(root, name, only=None):
    """Copy a real foreign-layout fixture (or just its `only` sub-path) into `root`."""
    source = FIXTURES / name
    for item in sorted(source.iterdir()) if only is None else [source / only]:
        target = Path(root) / item.name
        if item.is_dir():
            shutil.copytree(item, target)
        else:
            shutil.copy(item, target)


def run_status(root, *arguments):
    """Run `sdlc status`; return (exit code, stdout)."""
    output, errors = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
        try:
            code = main(["status", "--root", str(root)] + list(arguments))
        except SystemExit as error:  # argparse rejects an unknown command
            raise AssertionError(
                "sdlc status exited %s: %s" % (error.code, errors.getvalue())
            )
    return code, output.getvalue()


def get_status(root, *arguments):
    code, text = run_status(root, "--json", *arguments)
    assert code == 0, text
    return json.loads(text)


def init_git(root, message="initial"):
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com"]
    subprocess.run(git + ["init", "-q"], cwd=root, check=True)
    subprocess.run(git + ["add", "-A"], cwd=root, check=True)
    subprocess.run(
        git + ["commit", "-q", "--allow-empty", "-m", message], cwd=root, check=True
    )


def build_project(root, kind):
    """Write the fixture project for one state; returns the root."""
    if kind == "empty":
        return root
    if kind == "untraced":
        write(root, "src/app.py", "x = 1\n")
    if kind == "scaffolded":
        write(root, ".sdlc/config.json", "{}\n")
    if kind in ("drafted", "approved", "partial", "green"):
        write(root, ".sdlc/config.json", "{}\n")
        status = "**Status:** draft\n" if kind == "drafted" else ""
        write(root, ".sdlc/specs/demo/spec.md", SPEC % status)
    if kind in ("partial", "green"):
        write(root, "src/app.py", SOURCE)
    if kind == "green":
        write(root, "tests/test_app.py", TEST)
    return root


STATES = ("empty", "untraced", "scaffolded", "drafted", "approved", "partial")


def make_project(kind):
    return build_project(tempfile.mkdtemp(), kind)


def get_tree_hash(root):
    digest = hashlib.sha256()
    for directory, names, files in os.walk(root):
        names[:] = sorted(name for name in names if name != ".git")
        for name in sorted(files):
            path = os.path.join(directory, name)
            digest.update(os.path.relpath(path, root).encode())
            digest.update(Path(path).read_bytes())
    return digest.hexdigest()


def case_status_classifies_each_state():
    """UT-001: one fixture per state gives exactly the expected state list."""
    expected = {
        "empty": ["empty"],
        "untraced": ["untraced"],
        "scaffolded": ["scaffolded"],
        "drafted": ["drafted"],
        "approved": ["approved"],
        "partial": ["partial"],
    }
    for kind, states in expected.items():
        root = make_project(kind)
        try:
            assert get_status(root)["state"] == states, kind
        finally:
            shutil.rmtree(root)
    root = make_project("green")
    try:
        init_git(root)
        payload = get_status(root)
        assert payload["state"] == ["green"], payload
        assert payload["next"] is None, payload
        write(root, "src/new.py", "y = 1\n")
        payload = get_status(root)
        assert payload["next"]["skill"] == "sdlc-review", payload
        assert payload["next"]["args"] == [], payload
        assert "uncommitted" in payload["next"]["why"], payload
    finally:
        shutil.rmtree(root)
    root = tempfile.mkdtemp()
    try:
        copy_fixture(root, "kiro")
        assert get_status(root)["state"][0] == "foreign"
    finally:
        shutil.rmtree(root)
    root = tempfile.mkdtemp()
    try:
        init_git(root)
        assert get_status(root)["state"] == ["empty"], "green is exclusive"
        write(root, ".sdlc/specs/demo/spec.md", SPEC % "")
        assert "empty" not in get_status(root)["state"], "a tree with a spec"
    finally:
        shutil.rmtree(root)


def case_status_names_foreign_specs_by_kind():
    """UT-003: the foreign `why` counts each kind, with plurals that agree."""
    root = tempfile.mkdtemp()
    try:
        copy_fixture(root, "kiro")
        write(root, "docs/adr/ADR-001-x.md", "# ADR\n")
        copy_fixture(root, "speckit", only="specs")
        why = get_status(root)["next"]["why"]
        assert why == (
            "1 Kiro spec and 2 legacy SDLC paths live outside .sdlc/ "
            "and nothing is scaffolded."
        ), why
        shutil.rmtree(Path(root, "docs"))
        shutil.rmtree(Path(root, "specs"))
        why = get_status(root)["next"]["why"]
        assert why == "1 Kiro spec lives outside .sdlc/ and nothing is scaffolded.", why
    finally:
        shutil.rmtree(root)


def case_status_skips_a_spec_with_nothing_to_implement():
    """UT-001: a spec whose requirements are all exempt is never `approved`."""
    root = make_project("scaffolded")
    try:
        write(
            root,
            ".sdlc/specs/prompts/spec.md",
            "# Feature Spec: Prompts\n\n**Feature Key:** PROMPTS\n\n"
            "## Requirements\n\n- `REQ-001`: The skills SHALL say one thing.\n\n"
            "## Requirements With No In-Code Verification\n\n"
            "- `REQ-001`: in Markdown.\n\n## Test Plan\n\n| ID | Req |\n"
            "|----|-----|\n| UT-001 | REQ-001 |\n",
        )
        write(
            root, "tests/test_prompts.py", "# COVERS: PROMPTS:REQ-001, PROMPTS:UT-001\n"
        )
        assert "approved" not in get_status(root)["state"]
    finally:
        shutil.rmtree(root)


def case_status_next_follows_precedence():
    """UT-002: `foreign` outranks `untraced`; the lower step goes to `then`."""
    root = tempfile.mkdtemp()
    try:
        copy_fixture(root, "kiro")
        write(root, ".sdlc/config.json", "{}\n")
        write(root, "src/app.py", "x = 1\n")
        payload = get_status(root)
        assert payload["state"][:2] == ["foreign", "untraced"], payload
        assert payload["next"]["skill"] == "sdlc-init", payload
        assert payload["then"] == ["sdlc-adopt"], payload
        write(root, ".sdlc/templates/spec.md", "x\n")
        assert get_status(root)["next"]["skill"] == "sdlc-adopt"
    finally:
        shutil.rmtree(root)


def case_status_detects_foreign_kinds():
    """UT-003: real Kiro, Spec Kit, OpenSpec and legacy files give kind and path."""
    expected = {
        "kiro": ("kiro", ".kiro/specs/aggregate-device-support", None),
        "openspec": ("openspec", "openspec/specs/change-creation", None),
        "speckit": ("speckit", "specs/001-google-drive-auth-migration", None),
        "legacy": ("sdlc-legacy", "specs", "speckit"),
    }
    for name, (kind, path, fixture) in expected.items():
        root = tempfile.mkdtemp()
        try:
            if name == "legacy":
                copy_fixture(root, "speckit", only="specs")
            else:
                copy_fixture(root, fixture or name)
            assert get_status(root)["facts"]["foreign"] == [
                {"kind": kind, "path": path}
            ], name
        finally:
            shutil.rmtree(root)


def case_status_speckit_needs_specify_dir():
    """UT-004: `specs/x/spec.md` with `plan.md` is legacy until `.specify/` exists."""
    root = tempfile.mkdtemp()
    try:
        copy_fixture(root, "speckit", only="specs")
        plan = Path(root, "specs/001-google-drive-auth-migration/plan.md")
        assert plan.is_file()
        found = get_status(root)["facts"]
        assert [f["kind"] for f in found["foreign"]] == ["sdlc-legacy"], found
        assert found["specs"] == {"draft": 0, "approved": 1}, found
        shutil.copytree(FIXTURES / "speckit" / ".specify", Path(root, ".specify"))
        found = get_status(root)["facts"]
        assert [f["kind"] for f in found["foreign"]] == ["speckit"], found
        assert found["specs"] == {"draft": 0, "approved": 0}, found
    finally:
        shutil.rmtree(root)


def case_status_counts_facts():
    """UT-005: exact counts, `tests_run` false, and "tests not run" in the text."""
    root = tempfile.mkdtemp()
    try:
        write(root, ".sdlc/specs/demo/spec.md", SPEC % "")
        write(
            root,
            ".sdlc/specs/other/spec.md",
            (SPEC % "**Status:** draft\n").replace("DEMO", "OTHER"),
        )
        write(root, "src/app.py", SOURCE)
        write(root, "src/plain.py", "x = 1\n")
        write(root, "tests/test_app.py", TEST)
        facts = get_status(root)["facts"]
        assert facts == {
            "source": 2,
            "tests": 1,
            "traced": 1,
            "specs": {"draft": 1, "approved": 1},
            "tests_run": False,
            "foreign": [],
        }, facts
        code, text = run_status(root)
        assert code == 0 and "tests not run" in text, text
        assert "1 test file," in text and "2 source files," in text, text
    finally:
        shutil.rmtree(root)


def case_status_json_schema():
    """IT-001: `--json` has exactly the six keys, with their types."""
    root = make_project("approved")
    try:
        payload = get_status(root)
        assert set(payload) == {"version", "state", "facts", "next", "then", "read"}
        assert payload["version"] == 1 and isinstance(payload["state"], list)
        assert set(payload["next"]) == {"skill", "args", "why"}, payload["next"]
        assert isinstance(payload["then"], list) and isinstance(payload["read"], list)
        assert payload["next"] == {
            "skill": "sdlc-implement",
            "args": ["demo"],
            "why": payload["next"]["why"],
        }
        assert set(get_status(root, "--feature", "demo")) == set(payload) | {"feature"}
    finally:
        shutil.rmtree(root)


def case_status_next_block_resolves_slugs():
    """IT-002: `--next` prints only the action block, with the slug filled in."""
    root = make_project("approved")
    try:
        code, text = run_status(root, "--next")
        assert code == 0
        lines = text.splitlines()
        assert lines[0] == "Next:" and len(lines) == 2, text
        assert lines[1].startswith("  [ ] /sdlc-implement demo "), text
        assert "<slug>" not in text
    finally:
        shutil.rmtree(root)


def case_status_feature_next_free_id():
    """UT-006: next free ID counts spec.md and unpromoted deltas, not promoted ones."""
    root = tempfile.mkdtemp()
    try:
        spec = SPEC % "" + "\n- `REQ-002`: The system SHALL do two.\n"
        spec += "- `REQ-003`: REMOVED (2026-01-01) — gone.\n"
        write(root, ".sdlc/specs/demo/spec.md", spec)
        delta = "**Promoted**: %s\n\n### ADDED\n- `REQ-%s`: The system SHALL do more.\n"
        write(root, ".sdlc/specs/demo/quickfix-a.md", delta % ("no", "004"))
        write(root, ".sdlc/specs/demo/quickfix-b.md", delta % ("yes — folded", "009"))
        exempt = "### ADDED\n#### Requirements With No In-Code Verification\n"
        write(
            root,
            ".sdlc/specs/demo/quickfix-c.md",
            delta.replace("### ADDED\n", exempt) % ("no", "007"),
        )
        feature = get_status(root, "--feature", "demo")["feature"]
        assert feature == {
            "slug": "demo",
            "applies": "delta",
            "key": "DEMO",
            "next_req": "REQ-008",
        }, feature
        feature = get_status(root, "--feature", "fresh")["feature"]
        assert feature["applies"] == "spec" and feature["next_req"] == "REQ-001"
    finally:
        shutil.rmtree(root)


def case_status_is_read_only():
    """IT-003: no file in the working tree changes, in any state."""
    for kind in STATES + ("green",):
        root = make_project(kind)
        try:
            init_git(root)
            before = get_tree_hash(root)
            get_status(root)
            run_status(root, "--next")
            assert get_tree_hash(root) == before, kind
            status = subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=root,
                capture_output=True,
                text=True,
            )
            assert status.stdout == "", (kind, status.stdout)
        finally:
            shutil.rmtree(root)


def case_status_exit_zero_everywhere():
    """IT-004: every state, and a broken config, exit 0."""
    for kind in STATES + ("green",):
        root = make_project(kind)
        try:
            assert run_status(root)[0] == 0, kind
        finally:
            shutil.rmtree(root)
    root = make_project("approved")
    try:
        write(root, ".sdlc/config.json", "{not json")
        assert run_status(root)[0] == 0
    finally:
        shutil.rmtree(root)


def case_status_read_anchors_name_real_headings():
    """UT-007: every `read` anchor is a heading of the shipped CONVENTIONS.md."""
    from sdlc.status.route import READ_BY_STATE

    text = (REPO_ROOT / "src/sdlc/assets/CONVENTIONS.md").read_text(encoding="utf-8")
    anchors = {
        re.sub(r"[^a-z0-9 -]", "", heading.lower()).replace(" ", "-")
        for heading in re.findall(r"^#{2,3} (.+)$", text, re.M)
    }
    for state, wanted in READ_BY_STATE.items():
        for anchor in wanted:
            assert anchor in anchors, (state, anchor)


def case_init_names_foreign_layouts_and_adopt():
    """`sdlc init` beside a foreign layout says what it found and that adopt is next."""
    with tempfile.TemporaryDirectory() as root:
        copy_fixture(root, "kiro")
        write(root, "docs/product.md", "# Product\n")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main(["init", "--root", root])
        text = output.getvalue()
        assert code == 0, text
        assert ".kiro/specs/" in text and "docs" in text, text
        assert "/sdlc-adopt" in text, text
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            main(["init", "--root", root, "--json", "--dry-run"])
        payload = json.loads(output.getvalue())
        kinds = {item["kind"] for item in payload["foreign"]}
        assert {"kiro", "sdlc-legacy"} <= kinds, kinds
        assert payload["next"] == "/sdlc-adopt", "JSON must carry the next step too"


def case_approved_spec_over_untagged_code_routes_to_tagging():
    """UT-008: untagged code already there → `sdlc-adopt` to tag it, not implement."""
    layout = "\n## Code Layout\n\n| Path | Owns |\n|------|------|\n| `%s` | x |\n"
    cases = (
        ("", "src/shop/core.py", "sdlc-adopt"),  # no layout, untagged source
        (layout % "src/shop/", "src/shop/core.py", "sdlc-adopt"),
        (layout % "src/billing/", "src/shop/core.py", "sdlc-implement"),
    )
    for extra, source_path, skill in cases:
        root = make_project("approved")
        try:
            spec_path = Path(root) / ".sdlc/specs/demo/spec.md"
            spec_path.write_text(
                spec_path.read_text(encoding="utf-8") + extra, encoding="utf-8"
            )
            write(root, source_path, "x = 1\n")
            payload = get_status(root)
            assert payload["next"]["skill"] == skill, (extra, payload["next"])
            assert payload["state"][0] == "approved", payload["state"]
        finally:
            shutil.rmtree(root, ignore_errors=True)


def case_status_survives_a_failing_check_engine():
    """A crash inside the checks it runs is a reason to fix, never a traceback."""
    import sdlc.status.route as route

    def raise_error(*args, **kwargs):
        raise RuntimeError("check engine broke")

    original = route.run_checks
    route.run_checks = raise_error
    root = make_project("partial")
    try:
        code, text = run_status(root, "--json")
    finally:
        route.run_checks = original
        shutil.rmtree(root, ignore_errors=True)
    assert code == 0, text
    payload = json.loads(text)
    assert payload["next"]["skill"] == "sdlc-implement", payload["next"]


if __name__ == "__main__":
    os.chdir(REPO_ROOT)
    sys.exit(run_cases(globals()))

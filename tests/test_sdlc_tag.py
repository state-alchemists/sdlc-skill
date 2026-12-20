#!/usr/bin/env python3
"""Tests for `sdlc tag <file> <ID>...`: placing and merging a traceability header."""

# SPEC: .sdlc/specs/sdlc-tag/spec.md
# COVERS: TAG:REQ-001..010, TAG:UT-001..013

from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.cli.app import main
from sdlc.traceability.files import get_comment_lines
from sdlc.traceability.tags import parse_traceability_tags
from sdlc.workflow.implement import build_implement_prompt

DEMO_SPEC = """# Feature Spec: Demo

**Feature Key:** DEMO
**Status:** draft

## Requirements

%s
## Test Plan

| ID | Req |
|----|-----|
%s"""


def make_project(config="{}", extra_spec=False):
    """A project with a DEMO spec (REQ-001..012, UT-001..012) and a copy of VAL."""
    root = Path(tempfile.mkdtemp())
    write(root, ".sdlc/config.json", config + "\n")
    requirements = "".join(
        "- `REQ-%03d`: The system SHALL do %d.\n" % (n, n)
        for n in list(range(1, 13)) + [201]
    )
    plan = "".join("| UT-%03d | REQ-%03d |\n" % (n, n) for n in range(1, 13))
    write(root, ".sdlc/specs/demo/spec.md", DEMO_SPEC % (requirements, plan))
    shutil.copytree(REPO_ROOT / ".sdlc/specs/validator", root / ".sdlc/specs/validator")
    if extra_spec:
        write(
            root,
            ".sdlc/specs/twin/spec.md",
            DEMO_SPEC.replace("DEMO", "TWIN")
            % ("- `REQ-001`: The system SHALL do one.\n", "| UT-001 | REQ-001 |\n"),
        )
    return root


def write(root, relative_path, text):
    path = Path(root) / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return path


def run_tag(root, relative_path, *arguments):
    """Run `sdlc tag`; return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    argv = ["tag", str(Path(root) / relative_path), *arguments, "--root", str(root)]
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(argv)
        except SystemExit as error:  # the parser rejected the command
            code = error.code
    return code, out.getvalue(), err.getvalue()


def read(root, relative_path):
    return (Path(root) / relative_path).read_bytes().decode("utf-8")


def tag(root, relative_path, text, *arguments):
    """Write `text` to the file, tag it, and return the resulting text."""
    write(root, relative_path, text)
    code, out, err = run_tag(root, relative_path, *arguments)
    assert code == 0, (relative_path, out, err)
    return read(root, relative_path)


def case_a_test_file_gets_covers_and_a_source_file_implements():
    """UT-001: role from the file, comment syntax from the extension."""
    root = make_project()
    assert tag(root, "src/a.py", "x = 1\n", "DEMO:REQ-001") == (
        "# IMPLEMENTS: DEMO:REQ-001\n\nx = 1\n"
    )
    assert tag(root, "tests/test_a.py", "x = 1\n", "DEMO:REQ-001", "DEMO:UT-001") == (
        "# COVERS: DEMO:REQ-001, DEMO:UT-001\n\nx = 1\n"
    )
    assert tag(
        root, "src/b.py", "x = 1\n", "DEMO:REQ-001", "--role", "covers"
    ).startswith("# COVERS: DEMO:REQ-001\n")
    assert tag(root, "src/app.ts", "let a = 1;\n", "DEMO:REQ-002").startswith(
        "// IMPLEMENTS: DEMO:REQ-002\n"
    )
    assert tag(root, "src/s.css", "a {}\n", "DEMO:REQ-002").startswith(
        "/* IMPLEMENTS: DEMO:REQ-002 */\n"
    )
    assert tag(root, "src/p.sql", "select 1;\n", "DEMO:REQ-002").startswith(
        "-- IMPLEMENTS: DEMO:REQ-002\n"
    )
    assert tag(root, "src/p.tf", "x {}\n", "REQ-201").startswith(
        "# IMPLEMENTS: DEMO:REQ-201\n"
    ), "an unkeyed ID defined by one spec is written with its key"


def case_the_header_goes_after_the_preamble():
    """UT-002: shebang, encoding, licence, docstring, `<?php`, prolog, directive."""
    root = make_project()
    fixtures = {
        "src/a.py": (
            '#!/usr/bin/env python3\n# -*- coding: utf-8 -*-\n"""Doc."""\n\nimport os\n',
            '#!/usr/bin/env python3\n# -*- coding: utf-8 -*-\n"""Doc."""\n\n'
            "# IMPLEMENTS: DEMO:REQ-001\n\nimport os\n",
        ),
        "src/b.py": (
            "#!/usr/bin/env python3\nimport os\n",
            "#!/usr/bin/env python3\n\n# IMPLEMENTS: DEMO:REQ-001\n\nimport os\n",
        ),
        "src/main.go": (
            "// Copyright 2020 Acme\n// Licensed under MIT\n\npackage main\n",
            "// Copyright 2020 Acme\n// Licensed under MIT\n\n"
            "// IMPLEMENTS: DEMO:REQ-001\n\npackage main\n",
        ),
        "src/index.php": (
            "<?php\nnamespace A;\n",
            "<?php\n\n// IMPLEMENTS: DEMO:REQ-001\n\nnamespace A;\n",
        ),
        "src/data.xml": (
            '<?xml version="1.0"?>\n<root/>\n',
            '<?xml version="1.0"?>\n\n<!-- IMPLEMENTS: DEMO:REQ-001 -->\n\n<root/>\n',
        ),
        "src/m.sql": (
            "-- +goose Up\ncreate table t (id int);\n",
            "-- +goose Up\n\n-- IMPLEMENTS: DEMO:REQ-001\n\ncreate table t (id int);\n",
        ),
        "src/c.py": (
            '"""Doc."""\nimport os\n',
            '"""Doc."""\n\n# IMPLEMENTS: DEMO:REQ-001\n\nimport os\n',
        ),
    }
    for path, (before, after) in fixtures.items():
        assert tag(root, path, before, "DEMO:REQ-001") == after, path


def case_merging_keeps_every_id_sorted_with_ranges():
    """UT-003: a real header from this repository, one ID added."""
    root = make_project()
    original = (REPO_ROOT / "src/sdlc/traceability/engine.py").read_text(
        encoding="utf-8"
    )
    assert "# IMPLEMENTS: VAL:REQ-004, VAL:REQ-005, VAL:REQ-007" in original
    merged = tag(root, "src/engine.py", original, "VAL:REQ-006")
    old_lines, new_lines = original.splitlines(), merged.splitlines()
    assert len(old_lines) == len(new_lines)
    changed = [(a, b) for a, b in zip(old_lines, new_lines) if a != b]
    assert changed == [
        (
            "# IMPLEMENTS: VAL:REQ-004, VAL:REQ-005, VAL:REQ-007, VAL:REQ-024, VAL:NFR-001",
            "# IMPLEMENTS: VAL:REQ-004..007, VAL:REQ-024, VAL:NFR-001",
        )
    ], changed
    assert "# SPEC: .sdlc/specs/validator/spec.md" in new_lines


def get_ids(text, extension=".py", kind="IMPLEMENTS"):
    from sdlc.traceability.config import get_default_config

    tags = parse_traceability_tags(text, extension, get_default_config())
    return sorted("%s:%s" % pair for pair in tags[kind])


def case_a_component_file_is_tagged_inside_its_script():
    """UT-012: `.vue`, `.svelte` and `.astro` → `//` in the script; the validator reads it."""
    root = make_project()
    fixtures = {
        "src/A.vue": (
            '<template><div/></template>\n<script setup lang="ts">\nconst a = 1\n'
            "</script>\n",
            '<template><div/></template>\n<script setup lang="ts">\n\n'
            "// IMPLEMENTS: DEMO:REQ-001\n\nconst a = 1\n</script>\n",
        ),
        "src/B.svelte": (
            "<script>\n  let a = 1;\n</script>\n<p>x</p>\n",
            "<script>\n\n// IMPLEMENTS: DEMO:REQ-001\n\n  let a = 1;\n</script>\n<p>x</p>\n",
        ),
        "src/C.astro": (
            "---\nconst a = 1\n---\n<p>x</p>\n",
            "---\n\n// IMPLEMENTS: DEMO:REQ-001\n\nconst a = 1\n---\n<p>x</p>\n",
        ),
    }
    for path, (before, after) in fixtures.items():
        assert tag(root, path, before, "DEMO:REQ-001") == after, path
        extension = Path(path).suffix
        assert get_ids(after, extension) == ["DEMO:REQ-001"], path
        assert get_ids("<!-- IMPLEMENTS: DEMO:REQ-002 -->\n", extension) == [
            "DEMO:REQ-002"
        ], "an HTML comment still counts"
    script_astro = "<p>x</p>\n<script>\nlet a = 1\n</script>\n"
    assert "// IMPLEMENTS" in tag(root, "src/D.astro", script_astro, "DEMO:REQ-001")
    wrapped = '<script\n  lang="ts"\n  generic="T extends Array<string>"\n>\nconst a = 1\n</script>\n'
    expected = wrapped.replace(">\nconst", ">\n\n// IMPLEMENTS: DEMO:REQ-001\n\nconst")
    assert tag(root, "src/E.vue", wrapped, "DEMO:REQ-001") == expected
    attributes = (
        '<script lang="ts" generic="T extends Array<string>">\nconst a = 1\n</script>\n'
    )
    after = tag(root, "src/F.vue", attributes, "DEMO:REQ-001")
    assert after.splitlines()[1:3] == ["", "// IMPLEMENTS: DEMO:REQ-001"], after


def case_a_component_script_that_cannot_hold_a_header_is_refused():
    """UT-013: code on the opening line, or no script block → exit 2, a reason, a next step."""
    root = make_project()
    cases = (
        ("src/N.svelte", "<script>let n = 1</script>\n<h1>{n}</h1>\n", "its own line"),
        (
            "src/O.svelte",
            "<script>let n = 1\nlet m = 2</script>\n<p/>\n",
            "its own line",
        ),
        (
            "src/P.vue",
            "<script>let n = 1</script>\n<template><p/></template>\n",
            "its own line",
        ),
        ("src/Q.vue", "<template><p>x</p></template>\n", "add a <script> block"),
        ("src/R.svelte", "<h1>no script</h1>\n", "add a <script> block"),
        ("src/S.astro", "<h1>no script</h1>\n", "add a --- fence"),
    )
    for path, text, step in cases:
        write(root, path, text)
        code, out, err = run_tag(root, path, "DEMO:REQ-001")
        assert code == 2 and step in err, (path, code, err)
        assert "tag the file that uses the component" in err, (path, err)
        assert "no a " not in err, "ungrammatical refusal: " + err
        assert read(root, path) == text, path
    write(root, "src/t.php", "echo 1;\n")
    code, out, err = run_tag(root, "src/t.php", "DEMO:REQ-001")
    assert code == 2 and "no a " not in err and "<?php" in err, err
    assert "<script>" in tag(
        root, "src/U.svelte", "<script>\n  let n = 1</script>\n", "DEMO:REQ-001"
    )


def case_a_long_header_wraps_after_a_comma():
    """UT-004: continuation lines inside the limit; the validator reads every ID."""
    ids = ["DEMO:REQ-%03d" % n for n in (1, 3, 5, 7, 9, 11)] + [
        "DEMO:UT-%03d" % n for n in (2, 4, 6, 8, 10, 12)
    ]
    for config, limit in (
        ("{}", 88),
        ('{"opinions": {"lines": {"max_line_length": 50}}}', 50),
    ):
        root = make_project(config)
        text = tag(root, "tests/test_long.py", "x = 1\n", *ids)
        header = [line for line in text.splitlines() if line.startswith("#")]
        assert len(header) > 1, header
        assert all(len(line) <= limit for line in header), (limit, header)
        assert all(line.endswith(",") for line in header[:-1]), header
        assert header[0].startswith("# COVERS: ") and header[1].startswith("#   ")
        assert get_ids(text, kind="COVERS") == sorted(ids), text
    root = make_project()
    wrapped = (REPO_ROOT / "tests/test_sdlc_spec_verbs.py").read_text(encoding="utf-8")
    shutil.copytree(
        REPO_ROOT / ".sdlc/specs/spec-verbs", root / ".sdlc/specs/spec-verbs"
    )
    merged = tag(root, "tests/test_verbs.py", wrapped, "SPECV:REQ-001")
    assert get_ids(merged, kind="COVERS") == get_ids(wrapped, kind="COVERS")


def case_running_twice_changes_nothing():
    """UT-005: the second run writes nothing; line endings are kept."""
    root = make_project()
    for path, text in (
        ("src/a.py", '"""Doc."""\nimport os\n'),
        ("src/crlf.py", "x = 1\r\ny = 2\r\n"),
        ("src/s.css", "a {}\n"),
    ):
        first = tag(root, path, text, "DEMO:REQ-001..003", "DEMO:REQ-005")
        code, out, _ = run_tag(
            root, path, "DEMO:REQ-001..003", "DEMO:REQ-005", "--json"
        )
        assert code == 0 and json.loads(out)["changed"] is False, out
        assert read(root, path) == first, path
    assert "\n" not in read(root, "src/crlf.py").replace("\r\n", ""), "CRLF kept"
    assert read(root, "src/a.py").count("IMPLEMENTS:") == 1


def case_an_id_already_in_the_header_leaves_the_file_alone():
    """UT-011: no new ID means byte-identical, however the old header is laid out."""
    root = make_project()
    wide = (
        "# IMPLEMENTS: DEMO:REQ-001, DEMO:REQ-002, DEMO:REQ-003, DEMO:REQ-004, "
        "DEMO:REQ-006, DEMO:REQ-008, DEMO:REQ-010, DEMO:REQ-011\n"
    )
    assert len(wide) > 88
    twice = "# IMPLEMENTS: DEMO:REQ-002\n# IMPLEMENTS: DEMO:REQ-001\n"
    for text in (wide + "x = 1\n", twice + "x = 1\n"):
        write(root, "src/w.py", text)
        code, out, err = run_tag(root, "src/w.py", "DEMO:REQ-002", "--json")
        assert code == 0 and json.loads(out)["changed"] is False, (out, err)
        assert read(root, "src/w.py") == text, "an unchanged header is not rewrapped"
    write(root, "src/w.py", wide + "x = 1\n")
    assert run_tag(root, "src/w.py", "DEMO:REQ-005")[0] == 0
    assert "DEMO:REQ-001..006" in read(root, "src/w.py"), "a new ID still merges"
    assert max(len(line) for line in read(root, "src/w.py").splitlines()) <= 88


def case_an_undefined_or_ambiguous_id_is_refused():
    """UT-006: exit 2, nothing written, every ID named."""
    root = make_project(extra_spec=True)
    for arguments, named in (
        (("DEMO:REQ-099",), "DEMO:REQ-099"),
        (("DEMO:REQ-010..014",), "DEMO:REQ-013"),
        (("DEMO:REQ-005..002",), "REQ-005..002"),
        (("NOPE:REQ-001",), "NOPE:REQ-001"),
        (("UT-001",), "UT-001"),
    ):
        write(root, "src/a.py", "x = 1\n")
        code, out, err = run_tag(root, "src/a.py", *arguments)
        assert code == 2 and named in err, (arguments, err)
        assert read(root, "src/a.py") == "x = 1\n"


def case_a_file_that_cannot_carry_a_header_is_refused():
    """UT-007: formats, undeclared syntax and an unreadable header line."""
    root = make_project()
    cases = (
        ("data.json", "{}\n", "comment"),
        ("README.md", "# Title\n", "documentation"),
        ("thing.weird", "abc\n", "comments"),
        ("src/a.h", "int x;\n", "comments"),
        ("src/p.py", "# IMPLEMENTS: DEMO:REQ-001 and some prose\nx = 1\n", "prose"),
        ("src/m.ex", "defmodule M do\nend\n", "module docstring"),
        ("src/q.py", "# COVERS: DEMO:REQ-001 and some prose\nx = 1\n", "prose"),
    )
    for path, text, reason in cases:
        write(root, path, text)
        code, out, err = run_tag(root, path, "DEMO:REQ-002")
        assert code == 2 and reason in err, (path, err)
        assert "anchor P" not in err, "the refusal names an old anchor code: " + err
        assert read(root, path) == text
    declared = make_project('{"comments": {".h": {"line": ["//"], "block": []}}}')
    assert tag(declared, "src/a.h", "int x;\n", "DEMO:REQ-002").startswith(
        "// IMPLEMENTS:"
    )


def case_dry_run_prints_and_writes_nothing():
    """UT-008: the line and where it goes; the file stays as it was."""
    root = make_project()
    write(root, "src/a.py", '"""Doc."""\nimport os\n')
    code, out, _ = run_tag(root, "src/a.py", "DEMO:REQ-001", "--dry-run")
    assert code == 0 and "# IMPLEMENTS: DEMO:REQ-001" in out and "line 3" in out, out
    assert read(root, "src/a.py") == '"""Doc."""\nimport os\n'


def case_json_output_carries_the_header_facts():
    """UT-009: one object with the contracted keys."""
    root = make_project()
    write(root, "src/a.py", "x = 1\n")
    code, out, _ = run_tag(root, "src/a.py", "DEMO:REQ-001", "DEMO:REQ-002", "--json")
    data = json.loads(out)
    assert code == 0 and data["ok"] is True and data["kind"] == "IMPLEMENTS", data
    assert data["ids"] == ["DEMO:REQ-001", "DEMO:REQ-002"] and data["line"] == 1, data
    assert data["path"] == "src/a.py" and data["changed"] is True, data
    assert "message" in data


def case_the_implement_prompt_names_sdlc_tag():
    """UT-010: agents write headers with the command, and no `SPEC:` line."""
    root = make_project()
    prompt = build_implement_prompt(root, "demo", ".sdlc/docs")
    assert "sdlc tag" in prompt, prompt
    assert "SPEC:" not in prompt, prompt


def case_a_relative_path_is_read_against_root():
    """`--root` decides what a relative file means, not the shell's directory."""
    root = make_project()
    write(root, "src/app.py", "x = 1\n")
    out, err = io.StringIO(), io.StringIO()
    argv = ["tag", "src/app.py", "DEMO:REQ-001", "--root", str(root)]
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    assert code == 0, out.getvalue() + err.getvalue()
    assert "DEMO:REQ-001" in read(root, "src/app.py")


if __name__ == "__main__":
    sys.exit(run_cases(globals()))

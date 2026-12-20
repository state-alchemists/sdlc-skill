#!/usr/bin/env python3
"""Tests that an imported draft can be reviewed and approved, whatever it holds."""

# SPEC: .sdlc/specs/adopt-import/spec.md
# COVERS: IMPORT:REQ-003, IMPORT:REQ-004, IMPORT:REQ-006, IMPORT:UT-013

from __future__ import annotations

import contextlib
import io
import re
import shutil
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.cli.app import main

FIXTURES = REPO_ROOT / "tests" / "fixtures" / "foreign"
SLUGS = {
    "kiro": "aggregate-device-support",
    "speckit": "google-drive-auth-migration",
    "openspec": "change-creation",
}


def run(*arguments):
    """Run the CLI; return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main([str(item) for item in arguments])
        except SystemExit as error:
            code = error.code
    return code, out.getvalue(), err.getvalue()


def import_kind(kind):
    root = Path(tempfile.mkdtemp())
    shutil.copytree(FIXTURES / kind, root, dirs_exist_ok=True)
    assert run("init", "--root", root, "--no-baseline")[0] == 0
    code, out, err = run("adopt", "import", kind, "--root", root)
    assert code == 0, (kind, out, err)
    return root, root / ".sdlc" / "specs" / SLUGS[kind] / "spec.md"


def split_requirement(text):
    """Split a two-SHALL requirement at the `;` or `and` before its second SHALL."""
    second = text.index("SHALL", text.index("SHALL") + 1)
    cuts = [
        (text.rfind(separator, 0, second), separator) for separator in ("; ", " and ")
    ]
    cut, separator = max(cuts)
    assert cut > 0, text
    first = text[:cut].rstrip(",") + "."
    rest = text[cut + len(separator) :]
    return first, rest[0].upper() + rest[1:]


def clear_notes(path):
    """Split each noted requirement in two and empty its Note, as an author would."""
    lines = path.read_text(encoding="utf-8").splitlines()
    added = []
    count = len(re.findall(r"^- `REQ-\d+`", "\n".join(lines), re.M))
    for number, line in enumerate(lines):
        match = re.match(r"^\| (REQ-\d+) \| (.*?) \| (\d+ SHALLs: split) \|$", line)
        if not match:
            continue
        requirement = match.group(1)
        index = next(
            i
            for i, text in enumerate(lines)
            if text.startswith("- `%s`:" % requirement)
        )
        first, second = split_requirement(lines[index].split("`: ", 1)[1])
        lines[index] = "- `%s`: %s" % (requirement, first)
        count += 1
        added.append("- `REQ-%03d`: %s" % (count, second))
        lines[number] = "| %s | %s |  |" % (requirement, match.group(2))
    last = max(i for i, text in enumerate(lines) if re.match(r"^- `REQ-\d+`", text))
    lines[last + 1 : last + 1] = added
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def case_every_imported_draft_can_be_approved_once_its_notes_are_cleared():
    """UT-013: no `{{` placeholder is left; clearing the Notes is all approval needs."""
    for kind, slug in SLUGS.items():
        root, path = import_kind(kind)
        assert "{{" not in path.read_text(encoding="utf-8"), kind
        clear_notes(path)
        code, out, err = run("spec", "approve", slug, "--root", root)
        assert code == 0, (kind, out, err)
        assert "**Status:** approved" in path.read_text(encoding="utf-8"), kind
    root, path = import_kind("speckit")
    code, _, err = run("spec", "approve", SLUGS["speckit"], "--root", root)
    assert code == 2 and err.count("still carries a Note") == 3, err
    assert "{{" not in err, "the refusal names only the Notes: " + err
    text = path.read_text(encoding="utf-8")
    assert not re.search(r"^## Code Layout", text, re.M), "none declared"


raise SystemExit(run_cases(globals()))

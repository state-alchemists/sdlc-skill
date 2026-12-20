#!/usr/bin/env python3
"""Tests that an imported draft can be reviewed and approved, whatever it holds."""

# SPEC: .sdlc/specs/adopt-import/spec.md
# COVERS: IMPORT:REQ-003, IMPORT:REQ-004, IMPORT:REQ-006, IMPORT:UT-013..014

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
from sdlc.adopt.speckit import parse_speckit_spec
from sdlc.cli.app import main

FIXTURES = REPO_ROOT / "tests" / "fixtures" / "foreign"
SLUGS = {
    "kiro": "aggregate-device-support",
    "speckit": "google-drive-auth-migration",
    "openspec": "change-creation",
}
SCENARIOS_HEADING = "Acceptance scenarios (map to REQs while reviewing)"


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


def case_a_spec_kit_scenario_is_linked_to_a_requirement_or_kept_as_background():
    """UT-014: no test-plan row has an empty Req cell."""
    root, path = import_kind("speckit")
    text = path.read_text(encoding="utf-8")
    assert not re.findall(r"^\| UT-\d+ \|\s*\|", text, re.M), "a row with no Req"
    background = text.split("## Requirements")[0]
    assert "### %s" % SCENARIOS_HEADING in background, "scenarios kept as background"
    assert background.count("Given") == 10, "all ten scenarios survive, as written"
    source = (
        "# Feature Specification: Demo\n\n### User Story 2 - Save (Priority: P2)\n"
        "Save a file.\n\n**Acceptance Scenarios**:\n\n"
        "1. **Given** a file, **When** saved, **Then** it is stored.\n\n"
        "### Requirements\n\n"
        "- **FR-001**: The system MUST store files (User Story 2).\n"
        "- **FR-002**: The system MUST list files.\n"
    )
    spec = parse_speckit_spec(source, "specs/001-demo/spec.md")
    assert [(rows, "stored" in text) for rows, text in spec.plan_rows] == [((0,), True)]
    assert not [item for item in spec.background if item[0] == SCENARIOS_HEADING]


raise SystemExit(run_cases(globals()))

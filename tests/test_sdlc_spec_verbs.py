#!/usr/bin/env python3
"""Tests for `sdlc spec new | delta | approve`."""

# SPEC: .sdlc/specs/spec-verbs/spec.md
# COVERS: SPECV:REQ-001, SPECV:REQ-002, SPECV:REQ-003, SPECV:REQ-004,
#   SPECV:REQ-005, SPECV:REQ-006, SPECV:REQ-007, SPECV:REQ-008, SPECV:REQ-009,
#   SPECV:REQ-010,
#   SPECV:UT-001, SPECV:UT-002, SPECV:UT-003, SPECV:UT-004, SPECV:UT-005,
#   SPECV:UT-006, SPECV:UT-007, SPECV:UT-008, SPECV:UT-009, SPECV:UT-010,
#   SPECV:UT-011

from __future__ import annotations

import contextlib
import datetime
import io
import json
import re
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.artifacts.spec_verbs import find_imported_notes
from sdlc.cli.app import main

TODAY = datetime.date.today().isoformat()
READY_SPEC = (
    "# Feature Spec: Demo\n\n**Feature Key:** DEMO\n%s\n## Requirements\n\n"
    "- `REQ-001`: The system SHALL do one.\n\n## Test Plan\n\n| ID | Req |\n"
    "|----|-----|\n| UT-001 | REQ-001 |\n"
)


def make_root():
    root = Path(tempfile.mkdtemp())
    (root / ".sdlc").mkdir()
    (root / ".sdlc" / "config.json").write_text("{}\n", encoding="utf-8")
    return root


def run_spec(root, *arguments):
    """Run `sdlc spec ...`; return (exit code, stdout, stderr)."""
    output, errors = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
        code = main(["spec", *arguments, "--root", str(root)])
    return code, output.getvalue(), errors.getvalue()


def snapshot(root):
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def write_spec(root, text, slug="demo"):
    path = root / ".sdlc" / "specs" / slug / "spec.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def case_new_writes_a_draft_from_the_template():
    """UT-001: title, key, date filled; status directly after the key; rest left."""
    root = make_root()
    code, out, _ = run_spec(
        root, "new", "demo-thing", "--key", "DEMO", "--name", "Demo thing"
    )
    assert code == 0, out
    text = (root / ".sdlc/specs/demo-thing/spec.md").read_text(encoding="utf-8")
    assert text.startswith("# Feature Spec: Demo thing\n\n**Feature Key:** DEMO\n")
    assert "**Feature Key:** DEMO\n**Status:** draft\n" in text
    assert "{{FEATURE_NAME}}" not in text and "{{KEY}}" not in text
    assert "{{TODAY}}" not in text and TODAY in text
    assert "{{trigger}}" in text, "other placeholders are the author's"


def case_new_claims_the_key():
    """UT-002: the claim file holds the slug; a key already ours is accepted."""
    root = make_root()
    assert run_spec(root, "new", "demo", "--key", "DEMO")[0] == 0
    assert (root / ".sdlc/keys/DEMO").read_text(encoding="utf-8").strip() == "demo"
    other = make_root()
    (other / ".sdlc/keys").mkdir()
    (other / ".sdlc/keys/DEMO").write_text("demo\n", encoding="utf-8")
    assert run_spec(other, "new", "demo", "--key", "DEMO")[0] == 0
    assert (other / ".sdlc/specs/demo/spec.md").is_file()


def case_new_refuses_an_existing_spec_or_a_claimed_key():
    """UT-003: exit 2 and nothing written, naming what to use instead."""
    root = make_root()
    write_spec(root, READY_SPEC % "")
    before = snapshot(root)
    code, _, errors = run_spec(root, "new", "demo", "--key", "OTHER")
    assert code == 2 and "sdlc spec delta demo" in errors, errors
    assert snapshot(root) == before
    (root / ".sdlc/keys").mkdir()
    (root / ".sdlc/keys/TAKEN").write_text("someone-else\n", encoding="utf-8")
    before = snapshot(root)
    code, _, errors = run_spec(root, "new", "fresh", "--key", "TAKEN")
    assert code == 2 and "someone-else" in errors, errors
    assert snapshot(root) == before


def case_project_template_wins_over_the_shipped_one():
    """UT-004: the project copy of a template is used when it exists."""
    root = make_root()
    (root / ".sdlc/templates").mkdir()
    (root / ".sdlc/templates/spec.md").write_text(
        "# Feature Spec: {{FEATURE_NAME}}\n\n**Feature Key:** {{KEY}}\n\nPROJECT-COPY\n",
        encoding="utf-8",
    )
    assert run_spec(root, "new", "mine", "--key", "MINE")[0] == 0
    text = (root / ".sdlc/specs/mine/spec.md").read_text(encoding="utf-8")
    assert "PROJECT-COPY" in text
    assert "**Feature Key:** MINE\n**Status:** draft\n" in text, "status is added"
    (root / ".sdlc/templates/quickfix.md").write_text(
        "# Quickfix\n\n**Feature**: {{slug}}  **Key**: {{KEY}}\n\nPROJECT-DELTA\n"
        "**Promoted**: {{yes — folded into spec.md / no — kept standalone}}\n",
        encoding="utf-8",
    )
    assert run_spec(root, "delta", "mine")[0] == 0
    delta = next((root / ".sdlc/specs/mine").glob("quickfix-*.md"))
    assert "PROJECT-DELTA" in delta.read_text(encoding="utf-8")
    plain = make_root()
    assert run_spec(plain, "new", "mine", "--key", "MINE")[0] == 0
    shipped = (plain / ".sdlc/specs/mine/spec.md").read_text(encoding="utf-8")
    assert "PROJECT-COPY" not in shipped and "## Requirements" in shipped


def case_delta_writes_a_stamped_quickfix_and_prints_the_next_id():
    """UT-005: UTC-stamped file, Promoted: no, key and slug, the next free ID."""
    root = make_root()
    write_spec(root, READY_SPEC % "**Status:** approved 2026-01-01\n")
    code, out, _ = run_spec(root, "delta", "demo")
    assert code == 0 and "next free ID: REQ-002" in out, out
    deltas = sorted((root / ".sdlc/specs/demo").glob("quickfix-*.md"))
    assert len(deltas) == 1
    assert re.fullmatch(r"quickfix-\d{4}-\d\d-\d\dT\d\d-\d\d-\d\dZ\.md", deltas[0].name)
    text = deltas[0].read_text(encoding="utf-8")
    assert "**Promoted**: no — kept standalone" in text
    assert "**Feature**: demo  **Key**: DEMO" in text and TODAY in text
    other = root / ".sdlc/specs/demo/quickfix-2020-01-01T00-00-00Z.md"
    other.write_text(
        "**Promoted**: no — kept standalone\n\n### ADDED\n"
        "- `REQ-005`: The system SHALL add five.\n",
        encoding="utf-8",
    )
    code, out, _ = run_spec(root, "delta", "demo", "--dry-run")
    assert "next free ID: REQ-006" in out, out


def case_delta_without_a_spec_names_spec_new():
    """UT-006: exit 2, nothing written."""
    root = make_root()
    before = snapshot(root)
    code, _, errors = run_spec(root, "delta", "ghost")
    assert code == 2 and "sdlc spec new ghost" in errors, errors
    assert snapshot(root) == before


def case_approve_sets_the_status_adding_the_line():
    """UT-007: a draft becomes `approved <today>`; a missing line is added."""
    root = make_root()
    path = write_spec(root, READY_SPEC % "**Status:** draft\n")
    code, out, _ = run_spec(root, "approve", "demo")
    assert code == 0, out
    assert "**Status:** approved %s\n" % TODAY in path.read_text(encoding="utf-8")
    bare = write_spec(root, READY_SPEC % "", slug="bare")
    bare.write_text(bare.read_text(encoding="utf-8").replace("DEMO", "BARE"))
    assert run_spec(root, "approve", "bare")[0] == 0
    assert "**Feature Key:** BARE\n**Status:** approved %s\n" % TODAY in (
        bare.read_text(encoding="utf-8")
    )


def case_approve_refuses_placeholders_and_non_trace_errors():
    """UT-008: placeholders and non-trace ERRORs block; trace errors do not."""
    root = make_root()
    draft = READY_SPEC % "**Status:** draft\n"
    path = write_spec(root, draft.replace("do one.", "do {{thing}}."))
    before = path.read_bytes()
    code, _, errors = run_spec(root, "approve", "demo")
    assert code == 2 and "{{thing}}" in errors and "line 8" in errors, errors
    assert path.read_bytes() == before
    duplicate = draft.replace(
        "do one.\n", "do one.\n- `REQ-001`: The system SHALL do two.\n"
    )
    path.write_text(duplicate, encoding="utf-8")
    code, _, errors = run_spec(root, "approve", "demo")
    assert code == 2 and "dup-id" in errors, errors
    path.write_text(
        draft.replace("`REQ-001`:", "`REQ-001`: quoting `{{x}}`;") + "\n",
        encoding="utf-8",
    )
    code, out, errors = run_spec(root, "approve", "demo")
    assert code == 0, (out, errors)


def case_approve_refuses_an_imported_requirement_with_a_note():
    """UT-008: an Imported IDs row with a Note blocks; an empty Note does not."""
    root = make_root()
    table = (
        "\n## Imported IDs\n\n| ID | Original | Note |\n|----|----------|------|\n"
        "| REQ-001 | FR-001 | %s |\n"
    )
    draft = READY_SPEC % "**Status:** draft\n"
    path = write_spec(root, draft + table % "2 SHALLs: split")
    before = path.read_bytes()
    code, _, errors = run_spec(root, "approve", "demo")
    assert code == 2 and "REQ-001" in errors and "2 SHALLs: split" in errors, errors
    assert path.read_bytes() == before
    path.write_text(draft + table % "", encoding="utf-8")
    code, out, errors = run_spec(root, "approve", "demo")
    assert code == 0, (out, errors)


def case_an_escaped_pipe_does_not_move_text_into_the_note():
    """UT-008: only an unescaped `|` ends a cell of the Imported IDs table."""
    table = (
        "## Imported IDs\n\n| ID | Original | Note |\n|----|----------|------|\n"
        "| REQ-001 | Requirement: A \\| B |  |\n"
        "| REQ-002 | FR-2 | 2 SHALLs \\| split |\n"
    )
    found = find_imported_notes("# Spec\n\n" + table)
    assert found == ["REQ-002 still carries a Note: 2 SHALLs \\| split"], found


def case_approve_refuses_a_placeholder_in_a_code_layout_path():
    """UT-008: a `{{path}}` cell of the Code Layout table is not a quotation."""
    root = make_root()
    layout = (
        "\n## Code Layout\n\n| Path | Owns | Depends on |\n|------|------|----|\n"
        "| `%s` | the handlers | stdlib |\n"
    )
    path = write_spec(
        root, READY_SPEC % "**Status:** draft\n" + layout % "{{path/to/x/}}"
    )
    before = path.read_bytes()
    code, _, errors = run_spec(root, "approve", "demo")
    assert code == 2 and "{{path/to/x/}}" in errors, errors
    assert path.read_bytes() == before
    path.write_text(
        READY_SPEC % "**Status:** draft\n" + layout % "app/orders/", encoding="utf-8"
    )
    assert run_spec(root, "approve", "demo")[0] == 0


def case_approving_an_approved_spec_changes_nothing():
    """UT-009: same bytes, exit 0."""
    root = make_root()
    path = write_spec(root, READY_SPEC % "**Status:** approved 2020-02-02\n")
    before = path.read_bytes()
    code, out, _ = run_spec(root, "approve", "demo")
    assert code == 0 and "already approved" in out, out
    assert path.read_bytes() == before


def case_dry_run_writes_and_claims_nothing():
    """UT-010: the output lists the files; the tree stays as it was."""
    root = make_root()
    before = snapshot(root)
    code, out, _ = run_spec(root, "new", "demo", "--key", "DEMO", "--dry-run")
    assert code == 0 and "would create: .sdlc/specs/demo/spec.md" in out, out
    assert "would claim: DEMO" in out
    assert snapshot(root) == before and not (root / ".sdlc/keys").exists()
    write_spec(root, READY_SPEC % "")
    before = snapshot(root)
    code, out, _ = run_spec(root, "delta", "demo", "--dry-run")
    assert code == 0 and "would create:" in out and "quickfix-" in out, out
    assert snapshot(root) == before


def case_json_output_carries_ok_and_the_path():
    """UT-011: one JSON object per verb."""
    root = make_root()
    code, out, _ = run_spec(root, "new", "demo", "--key", "DEMO", "--json")
    data = json.loads(out)
    assert code == 0 and data["ok"] is True and data["slug"] == "demo", data
    assert data["key"] == "DEMO" and data["path"] == ".sdlc/specs/demo/spec.md", data
    code, out, _ = run_spec(root, "delta", "demo", "--json")
    data = json.loads(out)
    assert data["ok"] and data["path"].endswith(".md") and data["next_req"], data
    code, out, _ = run_spec(root, "approve", "ghost", "--json")
    assert code == 2 and json.loads(out)["ok"] is False


def case_approve_json_names_the_spec():
    """The JSON says which spec: project-relative path, slug and key."""
    root = make_root()
    write_spec(root, READY_SPEC % "")
    code, out, _ = run_spec(root, "approve", "demo", "--json")
    payload = json.loads(out)
    assert code == 0, out
    assert payload["path"] == ".sdlc/specs/demo/spec.md", payload
    assert payload["slug"] == "demo" and payload["key"] == "DEMO", payload


def case_an_indented_approved_line_is_left_alone():
    """An indented status line is still a status line: no second one is added."""
    root = make_root()
    path = write_spec(root, READY_SPEC % "  **Status:** approved\n")
    before = path.read_bytes()
    code, out, _ = run_spec(root, "approve", "demo")
    assert code == 0 and "already approved" in out, out
    assert path.read_bytes() == before


if __name__ == "__main__":
    sys.exit(run_cases(globals()))

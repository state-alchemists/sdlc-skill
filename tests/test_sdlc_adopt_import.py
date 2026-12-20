#!/usr/bin/env python3
"""Tests for `sdlc adopt survey` and `sdlc adopt import`, on real foreign specs."""

# SPEC: .sdlc/specs/adopt-import/spec.md
# COVERS: IMPORT:REQ-001..010, IMPORT:NFR-001, IMPORT:UT-001..012, IMPORT:UT-015..017

from __future__ import annotations

import contextlib
import io
import json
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
from sdlc.adopt.kiro import parse_kiro_spec
from sdlc.adopt.model import get_shall_note
from sdlc.cli.app import main

FIXTURES = REPO_ROOT / "tests" / "fixtures" / "foreign"
SOURCES = {
    "kiro": ".kiro/specs/aggregate-device-support/requirements.md",
    "speckit": "specs/001-google-drive-auth-migration/spec.md",
    "openspec": "openspec/specs/change-creation/spec.md",
}
SLUGS = {
    "kiro": "aggregate-device-support",
    "speckit": "google-drive-auth-migration",
    "openspec": "change-creation",
}
# kind -> (requirements, plan rows, requirements with a note)
EXPECTED = {"kiro": (19, 0, 0), "speckit": (8, 0, 3), "openspec": (3, 15, 0)}


def make_project(kind):
    """A copy of one real fixture, scaffolded, with no baseline recorded."""
    root = Path(tempfile.mkdtemp())
    shutil.copytree(FIXTURES / kind, root, dirs_exist_ok=True)
    run("init", "--root", root, "--no-baseline")
    return root


def run(*arguments):
    """Run the CLI; return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main([str(item) for item in arguments])
        except SystemExit as error:
            code = error.code
    return code, out.getvalue(), err.getvalue()


def read(root, relative):
    return (Path(root) / relative).read_text(encoding="utf-8")


def write(root, relative, text):
    path = Path(root) / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def get_status(root):
    """Return the `sdlc status --json` payload."""
    return json.loads(run("status", "--root", root, "--json")[1])


def import_kind(kind):
    root = make_project(kind)
    code, out, err = run("adopt", "import", kind, "--root", root)
    assert code == 0, (kind, out, err)
    return root


def spec_text(root, kind):
    return read(root, ".sdlc/specs/%s/spec.md" % SLUGS[kind])


def case_survey_lists_each_subsystem_and_writes_nothing():
    """UT-001: files, lines, tagged and inbound per directory; no file changes."""
    root = Path(tempfile.mkdtemp())
    write(root, "core/base.py", "# IMPLEMENTS: X:REQ-001\nVALUE = 1\n")
    write(root, "core/more.py", "OTHER = 2\n")
    write(root, "app/main.py", "from core.base import VALUE\n\nprint(VALUE)\n")
    before = sorted(str(p) for p in root.rglob("*"))
    code, out, err = run("adopt", "survey", "--root", root, "--json")
    assert code == 0, (out, err)
    found = {item["path"]: item for item in json.loads(out)["subsystems"]}
    assert found["core"]["files"] == 2 and found["core"]["tagged"] == 1, found
    assert found["core"]["lines"] == 3 and found["core"]["inbound"] == 1, found
    assert found["app"]["inbound"] == 0, found
    assert sorted(str(p) for p in root.rglob("*")) == before, "survey wrote a file"
    assert "core" in run("adopt", "survey", "--root", root)[1]


def case_survey_orders_by_dependence_then_size_and_names_the_next_step():
    """UT-002: most imported first, then the smaller; the next step is `/sdlc-adopt`."""
    root = Path(tempfile.mkdtemp())
    write(root, "core/base.py", "VALUE = 1\n" * 20)
    write(root, "app/main.py", "from core.base import VALUE\n" + "x = 1\n" * 9)
    write(root, "extra/one.py", "x = 1\n" * 3)
    payload = json.loads(run("adopt", "survey", "--root", root, "--json")[1])
    order = [item["path"] for item in payload["subsystems"]]
    assert order == ["core", "extra", "app"], order
    assert payload["next"]["skill"] == "sdlc-adopt", payload["next"]
    assert payload["next"]["args"] == ["core"], payload["next"]
    text = run("adopt", "survey", "--root", root)[1]
    assert text.rstrip().splitlines()[-1].lstrip().startswith("[ ] /sdlc-adopt core")


def case_import_writes_a_draft_per_source_and_leaves_the_source():
    """UT-003: a claimed key, `**Imported from:**`, and the source byte for byte."""
    for kind, source in SOURCES.items():
        root = make_project(kind)
        original = (root / source).read_bytes()
        code, out, err = run("adopt", "import", kind, "--root", root)
        assert code == 0, (kind, out, err)
        text = spec_text(root, kind)
        assert "**Status:** draft" in text, kind
        assert "**Imported from:** %s" % source in text, kind
        key = re.search(r"\*\*Feature Key:\*\* (\S+)", text).group(1)
        assert (root / ".sdlc/keys" / key).is_file(), "key %s not claimed" % key
        assert "## Code Layout" in text and "## Test Plan" in text, "template sections"
        assert (root / source).read_bytes() == original, "the source was touched"


def case_each_kind_maps_to_the_counts_it_should():
    """UT-004: requirements and plan rows per fixture; text equals the source."""
    for kind, (requirements, rows, _) in EXPECTED.items():
        root = import_kind(kind)
        text = spec_text(root, kind)
        assert len(re.findall(r"^- `REQ-\d+`", text, re.M)) == requirements, kind
        assert len(re.findall(r"^\| UT-\d+ \|", text, re.M)) == rows, kind
    root = import_kind("speckit")
    source = read(root, SOURCES["speckit"])
    first = re.search(r"\*\*FR-001\*\*: (.*)", source).group(1)
    assert "- `REQ-001`: %s\n" % first.replace("MUST", "SHALL") in spec_text(
        root, "speckit"
    )
    kiro = import_kind("kiro")
    criterion = re.search(r"^1\. (.*)$", read(kiro, SOURCES["kiro"]), re.M).group(1)
    assert "- `REQ-001`: %s\n" % criterion in spec_text(kiro, "kiro"), "kept verbatim"
    assert "| REQ-001 | 1.1 |" in spec_text(kiro, "kiro")
    openspec = import_kind("openspec")
    assert "| REQ-001 | Change Creation |" in spec_text(openspec, "openspec")
    when = "WHEN `x` is called, THEN `y` SHALL hold."
    sample = "### Requirement 1: T\n#### Acceptance Criteria\n1. " + when + "\n"
    parsed = parse_kiro_spec("# Requirements: S\n\n" + sample, "s.md")
    assert parsed.requirements[0].text == "WHEN `x` is called, `y` SHALL hold."


def case_a_requirement_with_two_shalls_stays_one_and_is_noted():
    """UT-005: the source's words kept; the note names what to fix."""
    root = import_kind("speckit")
    text = spec_text(root, "speckit")
    for number, original in ((2, "FR-002"), (4, "FR-004"), (8, "FR-008")):
        assert "| REQ-%03d | %s | 2 SHALLs: split |" % (number, original) in text
    assert text.count("SHALLs: split |") == 3
    for kind in ("kiro", "openspec"):
        assert "split |" not in spec_text(import_kind(kind), kind), kind
    assert get_shall_note("The system provides x.") == "no SHALL: rewrite"
    assert get_shall_note("The system SHALL do x.") == ""


def case_imported_ids_table_is_ignored_by_the_validator():
    """UT-006: the Original column names no requirement and raises no finding."""
    root = import_kind("kiro")
    text = spec_text(root, "kiro")
    assert "## Imported IDs" in text and "| ID | Original | Note |" in text
    code, out, _ = run("validate", "--root", root, "--json")
    findings = json.loads(out)["findings"]
    table = text.index("## Imported IDs")
    start = text[:table].count("\n") + 1
    for finding in findings:
        if not finding["location"].endswith("/spec.md"):
            line = int(finding["location"].rsplit(":", 1)[-1])
            assert line < start, ("a finding inside the Imported IDs table", finding)
    assert not [item for item in findings if item["severity"] == "ERROR"], findings


def case_an_imported_source_is_no_longer_foreign_or_a_spec():
    """UT-007: `status` lists no foreign entry; the Spec Kit source raises nothing."""
    for kind in SOURCES:
        root = make_project(kind)
        before = json.loads(run("status", "--root", root, "--json")[1])
        assert before["facts"]["foreign"], kind
        run("adopt", "import", kind, "--root", root)
        after = json.loads(run("status", "--root", root, "--json")[1])
        assert after["facts"]["foreign"] == [], (kind, after["facts"]["foreign"])
    root = import_kind("speckit")
    findings = json.loads(run("check", "--root", root, "--json")[1])["findings"]
    assert not [f for f in findings if f["check"] == "feature-key"], findings
    again = run("adopt", "import", "speckit", "--root", root)
    assert "No speckit spec found" in again[1] + again[2], again
    assert len(list((root / ".sdlc/specs").glob("*/spec.md"))) == 1, "imported twice"


def case_legacy_import_moves_each_artifact_or_refuses():
    """UT-008: `git mv` inside a repository; an existing target moves nothing."""
    root = Path(tempfile.mkdtemp())
    shutil.copytree(FIXTURES / "speckit" / "specs", root / "specs")
    run("init", "--root", root, "--no-baseline")
    for command in (["init", "-q"], ["add", "-A"]):
        subprocess.run(["git", "-C", str(root)] + command, check=True)
    subprocess.run(
        ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t"]
        + ["commit", "-q", "-m", "base"],
        check=True,
    )
    blocked = Path(tempfile.mkdtemp())
    shutil.copytree(FIXTURES / "speckit" / "specs", blocked / "specs")
    write(blocked, ".sdlc/specs/other/spec.md", "# x\n")
    code, out, err = run("adopt", "import", "legacy", "--root", blocked)
    assert code == 2 and "already exist" in err, (code, out, err)
    assert (blocked / "specs").is_dir(), "a refusal moved something"
    code, out, err = run("adopt", "import", "legacy", "--root", root)
    assert code == 0, (out, err)
    moved = ".sdlc/specs/001-google-drive-auth-migration/spec.md"
    assert (root / moved).is_file() and not (root / "specs").exists()
    status = subprocess.run(
        ["git", "-C", str(root), "status", "--porcelain"],
        capture_output=True,
        text=True,
    ).stdout
    assert re.search(r"^R", status, re.M), "not a git rename: %s" % status


def case_documents_already_at_docs_root_are_not_legacy():
    """UT-015: with `layout.docs_root` = `docs`, `docs/` and `docs/adr` stay put."""
    root = Path(tempfile.mkdtemp())
    run("init", "--root", root, "--no-baseline")
    config_path = root / ".sdlc" / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config.setdefault("layout", {})["docs_root"] = "docs"
    config_path.write_text(json.dumps(config), encoding="utf-8")
    write(root, "docs/product.md", "# Product\n")
    write(root, "docs/adr/ADR-001-choice.md", "# ADR-001\n")
    code, out, err = run("adopt", "import", "legacy", "--root", root)
    assert code != 0 and "No legacy artifact" in out + err, (code, out, err)
    assert "already exist" not in out + err, (out, err)
    payload = json.loads(run("status", "--root", root, "--json")[1])
    assert "/sdlc-adopt" not in json.dumps(payload), payload


def case_a_source_that_cannot_be_imported_fails_the_run():
    """UT-016: a taken slug → exit 2 naming that source; the other draft is written."""
    root = make_project("openspec")
    shutil.copytree(
        root / "openspec/specs/change-creation", root / "openspec/specs/sign-in"
    )
    write(root, ".sdlc/specs/change-creation/spec.md", "# Feature Spec: taken\n")
    code, out, err = run("adopt", "import", "openspec", "--root", root)
    assert code == 2, (code, out, err)
    assert "skipped openspec/specs/change-creation/spec.md" in out + err, (out, err)
    assert (root / ".sdlc/specs/sign-in/spec.md").is_file(), "the other was not written"
    assert (root / ".sdlc/specs/change-creation/spec.md").read_text() == (
        "# Feature Spec: taken\n"
    ), "the taken spec was overwritten"


def case_spec_kit_specs_are_not_moved_as_legacy():
    """UT-017: `specs/` beside `.specify/` is Spec Kit's; legacy import names the import."""
    root = make_project("speckit")
    code, out, err = run("adopt", "import", "legacy", "--root", root)
    assert code != 0 and "sdlc adopt import speckit" in out + err, (code, out, err)
    assert (root / "specs/001-google-drive-auth-migration/spec.md").is_file()
    assert not (root / ".sdlc/specs").exists(), "Spec Kit specs were moved"
    write(root, "specs/old-billing/design.md", "# Design\n")
    legacy = [
        i["path"]
        for i in get_status(root)["facts"]["foreign"]
        if i["kind"] == "sdlc-legacy"
    ]
    assert legacy == ["specs/old-billing"], legacy
    code, out, err = run("adopt", "import", "legacy", "--root", root)
    assert code == 0 and "specs/old-billing -> .sdlc/specs/old-billing" in out, (
        out,
        err,
    )
    assert (root / ".sdlc/specs/old-billing/design.md").is_file()
    assert (root / "specs/001-google-drive-auth-migration/spec.md").is_file()


def case_dry_run_and_json_report_without_writing():
    """UT-009: `would create:` lines and no file; `--json` carries the same list."""
    root = make_project("openspec")
    code, out, err = run("adopt", "import", "openspec", "--root", root, "--dry-run")
    assert code == 0 and "would create .sdlc/specs/change-creation/spec.md" in out, out
    assert not (root / ".sdlc/specs").exists(), "a dry run wrote a spec"
    assert not (root / ".sdlc/keys/CC").exists(), "a dry run claimed a key"
    code, out, _ = run("adopt", "import", "openspec", "--root", root, "--json")
    payload = json.loads(out)
    assert payload["ok"] is True and payload["imported"][0]["requirements"] == 3
    assert payload["imported"][0]["path"] == ".sdlc/specs/change-creation/spec.md"


def case_check_exits_zero_after_each_import():
    """UT-010: first run never red: `check` without `--strict` exits 0."""
    for kind in SOURCES:
        root = import_kind(kind)
        code, out, err = run("check", "--root", root)
        assert code == 0, (kind, out, err)


def case_a_lone_package_under_src_is_split_into_its_subpackages():
    """UT-011: `src/myapp/{core,api,cli}` is three subsystems, imports by name or `..`."""
    root = Path(tempfile.mkdtemp())
    for name in ("myapp", "myapp/core", "myapp/api", "myapp/cli"):
        write(root, "src/%s/__init__.py" % name, "")
    write(root, "src/myapp/core/a.py", "VALUE = 1\n")
    write(root, "src/myapp/api/b.py", "from myapp.core import a\n\nB = a.VALUE\n")
    write(root, "src/myapp/cli/c.py", "from ..api import b\nfrom ..core import a\n")
    payload = json.loads(run("adopt", "survey", "--root", root, "--json")[1])
    found = [(i["path"], i["inbound"]) for i in payload["subsystems"]]
    assert found == [
        ("src/myapp/core", 2),
        ("src/myapp/api", 1),
        ("src/myapp/cli", 0),
    ], found
    assert payload["next"]["args"] == ["src/myapp/core"], payload["next"]
    other = Path(tempfile.mkdtemp())
    write(other, "cmd/tool/main.py", "print(1)\n")
    write(other, "cmd/tool/util/u.py", "X = 1\n")
    write(other, "cmd/tool/log/l.py", "Y = 1\n")
    names = {
        i["path"]
        for i in json.loads(run("adopt", "survey", "--root", other, "--json")[1])[
            "subsystems"
        ]
    }
    assert names == {"cmd/tool", "cmd/tool/util", "cmd/tool/log"}, names


def case_dot_directories_and_directories_without_code_are_not_subsystems():
    """UT-012: `.github` and a docs-only directory are not listed."""
    root = Path(tempfile.mkdtemp())
    write(root, "core/a.py", "VALUE = 1\n")
    write(root, ".github/scripts/x.py", "print(1)\n")
    write(root, "docs/readme.md", "hello\n")
    write(root, "setup.py", "print(2)\n")
    payload = json.loads(run("adopt", "survey", "--root", root, "--json")[1])
    names = sorted(i["path"] for i in payload["subsystems"])
    assert names == ["(project root)", "core"], names
    assert payload["next"]["args"] != [".github"], payload["next"]


raise SystemExit(run_cases(globals()))

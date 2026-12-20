#!/usr/bin/env python3
"""Tests for `sdlc show` and `sdlc rules`: reading the bundle without scaffolding."""

# SPEC: .sdlc/specs/assets/spec.md
# COVERS: ASSET:REQ-001, ASSET:REQ-002, ASSET:REQ-003, ASSET:UT-001, ASSET:UT-002, ASSET:UT-003,
#   ASSET:REQ-004, ASSET:REQ-005, ASSET:REQ-006, ASSET:REQ-007, ASSET:UT-004,
#   ASSET:UT-005, ASSET:UT-006, ASSET:UT-007

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.cli.app import main


def case_show_prints_a_shipped_asset():
    """`sdlc show CONVENTIONS.md` prints the shipped file and exits 0."""
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        code = main(["show", "CONVENTIONS.md"])
    assert code == 0
    assert "## Artifact paths" in output.getvalue()


def case_show_refuses_unknown_and_escaping_paths():
    """An absent path, an absolute path, and `..` are all refused."""
    for asset in ("nope.md", "/etc/passwd", "../pyproject.toml"):
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors), contextlib.redirect_stdout(
            io.StringIO()
        ):
            code = main(["show", asset])
        assert code == 2, asset
        assert "No shipped asset" in errors.getvalue(), asset


def case_show_json_carries_path_and_content():
    """`--json` wraps the path and the file's text."""
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        code = main(["show", "templates/spec.md", "--json"])
    assert code == 0
    payload = json.loads(output.getvalue())
    assert payload["ok"] is True
    assert payload["path"] == "templates/spec.md"
    assert "Feature Spec" in payload["content"]


def case_rules_prints_one_section():
    """A topic prints its section only: from its heading to the next one."""
    for topic in ("legacy-layout", "CONVENTIONS.md#legacy-layout", "ears"):
        code, out, _ = _run(["rules", topic])
        assert code == 0, topic
        assert out.startswith("## "), out[:80]
        assert out.count("\n## ") == 0, "printed more than one section for %s" % topic
    code, out, _ = _run(["rules", "dates--approval-tiers"])
    assert code == 0 and "## Dates & approval tiers" in out, out[:80]
    code, out, _ = _run(["rules", "placement-anchors"])
    assert code == 0 and "## Placement anchors" in out, "ANNOTATION.md sections"
    from sdlc.status.route import READ_BY_STATE

    for anchors in READ_BY_STATE.values():
        for anchor in anchors:
            assert _run(["rules", anchor])[0] == 0, "status names unknown %s" % anchor


def case_rules_prefers_the_projects_own_copy():
    """A project that edited `.sdlc/CONVENTIONS.md` gets its own text back."""
    with tempfile.TemporaryDirectory() as root:
        conventions = Path(root) / ".sdlc" / "CONVENTIONS.md"
        conventions.parent.mkdir()
        conventions.write_text("# C\n\n## Legacy layout\n\nOurs.\n", encoding="utf-8")
        code, out, _ = _run(["rules", "legacy-layout", "--root", root])
        assert code == 0 and "Ours." in out, out
        code, out, _ = _run(["rules", "placement-anchors", "--root", root])
        assert code == 0, "ANNOTATION.md falls back to the shipped copy"


def case_rules_lists_every_topic():
    """With no topic, every section of both documents is listed with its source."""
    code, out, _ = _run(["rules"])
    assert code == 0
    assert "legacy-layout" in out and "CONVENTIONS.md" in out, out
    assert "placement-anchors" in out and "ANNOTATION.md" in out, out
    code, out, _ = _run(["rules", "--json"])
    topics = {item["topic"] for item in json.loads(out)["topics"]}
    assert "session-handoff" in topics, topics


def case_rules_refuses_unknown_and_ambiguous_topics():
    """No match, or several, exits 2 and names the topics to choose from."""
    code, _, errors = _run(["rules", "nosuch"])
    assert code == 2 and "legacy-layout" in errors, errors
    code, _, errors = _run(["rules", "comment"])
    assert code == 2 and "Several topics" in errors, errors


def _run(arguments):
    """Run the CLI in this process; return (exit code, stdout, stderr)."""
    output, errors = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
        code = main(arguments)
    return code, output.getvalue(), errors.getvalue()


if __name__ == "__main__":
    sys.exit(run_cases(globals()))

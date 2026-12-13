#!/usr/bin/env python3
"""Tests for the weed register, its CLI, and the excuse-comment gate."""

# SPEC: .sdlc/specs/garden/spec.md
# COVERS: GARDEN:REQ-001, GARDEN:REQ-002, GARDEN:REQ-003, GARDEN:REQ-004, GARDEN:REQ-005, GARDEN:REQ-006, GARDEN:UT-001, GARDEN:UT-002, GARDEN:UT-003, GARDEN:UT-004, GARDEN:UT-005, GARDEN:UT-006, GARDEN:UT-007, GARDEN:UT-008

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
from sdlc.checks.comments import check_excuse_comments
from sdlc.checks.finding import CheckReport
from sdlc.cli.app import main
from sdlc.config.schema import parse_engine_config
from sdlc.garden.weeds import (
    WEEDS_RELATIVE_PATH,
    add_weed,
    close_weed,
    list_weeds,
    load_weeds,
)


def case_weed_add_stores_an_open_weed_with_a_stable_id():
    """Adding two weeds gives sequential ids and open status with the date."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        first, message = add_weed(
            root,
            "Timers patch the loop",
            "src/app.py:42",
            "comment-excuse",
            today="2026-12-05",
        )
        second, _ = add_weed(
            root,
            "Retry cap is not asserted",
            "tests/test_app.py:9",
            "file-length",
            today="2026-12-05",
        )
        assert first is not None and second is not None, message
        assert (first.weed_id, first.status, first.opened) == (
            "WEED-001",
            "open",
            "2026-12-05",
        )
        assert second.weed_id == "WEED-002"
        stored, errors = load_weeds(root)
        assert not errors and len(stored) == 2


def case_weed_add_refuses_a_duplicate_symptom():
    """The same symptom (ignoring case) returns the existing id and writes nothing."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        add_weed(
            root,
            "Timers patch the loop",
            "src/app.py:42",
            "comment-excuse",
            today="2026-12-05",
        )
        before = (root / WEEDS_RELATIVE_PATH).read_text(encoding="utf-8")
        existing, message = add_weed(
            root,
            "timers patch the loop",
            "src/other.py:1",
            "naming-denied",
            today="2026-12-05",
        )
        assert existing is not None and existing.weed_id == "WEED-001", message
        assert (root / WEEDS_RELATIVE_PATH).read_text(encoding="utf-8") == before
        assert "already records" in message


def case_weed_close_marks_pruned_and_keeps_the_record():
    """Closing sets the prune date and keeps the weed; an unknown id is refused."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        add_weed(
            root,
            "Timers patch the loop",
            "src/app.py:42",
            "comment-excuse",
            today="2026-12-05",
        )
        ok, message = close_weed(root, "WEED-001", today="2026-12-06")
        assert ok, message
        weeds, errors = load_weeds(root)
        assert not errors
        assert (weeds[0].status, weeds[0].closed) == ("pruned", "2026-12-06")
        ok, message = close_weed(root, "WEED-999", today="2026-12-06")
        assert not ok and "Unknown weed" in message


def case_weed_list_filters_by_status_and_emits_json():
    """The CLI lists one status and emits parseable JSON for the same view."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        add_weed(
            root,
            "Timers patch the loop",
            "src/app.py:42",
            "comment-excuse",
            today="2026-12-05",
        )
        add_weed(
            root,
            "Retry cap is not asserted",
            "tests/test_app.py:9",
            "file-length",
            today="2026-12-05",
        )
        close_weed(root, "WEED-002", today="2026-12-06")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main(
                ["weed", "list", "--root", str(root), "--status", "open", "--json"]
            )
        assert code == 0
        payload = json.loads(output.getvalue())
        assert [weed["id"] for weed in payload["weeds"]] == ["WEED-001"]
        assert payload["errors"] == []
        weeds, errors = list_weeds(root, status="pruned")
        assert not errors and [weed.weed_id for weed in weeds] == ["WEED-002"]


def case_check_reports_open_garden_debt():
    """A whole-project check names the open weeds waiting for a gate."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        add_weed(
            root,
            "Timers patch the loop",
            "src/app.py:42",
            "comment-excuse",
            today="2026-12-05",
        )
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main(["check", "--root", str(root), "--json"])
        assert code == 0
        findings = json.loads(output.getvalue())["findings"]
        messages = [
            item["message"] for item in findings if item["check"] == "garden-debt"
        ]
        assert messages and "1 open weed" in messages[0], messages


def case_comment_excuse_is_flagged_and_a_constraint_is_not():
    """An excuse comment is flagged; a constraint comment is not."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write(
            root, "src/app.py", "# for now, poll the queue every second\nvalue = 1\n"
        )
        config, errors = parse_engine_config(
            {"shape": {"enabled": True, "check_excuse_comments": True}}
        )
        assert not errors
        report = CheckReport()
        check_excuse_comments(root, config, ["src/app.py"], report)
        assert any(item.check == "comment-excuse" for item in report.findings)

        _write(
            root,
            "src/safe.py",
            "# Retry cap is two; the loop cannot spin forever.\nvalue = 1\n",
        )
        safe_report = CheckReport()
        check_excuse_comments(root, config, ["src/safe.py"], safe_report)
        assert not any(item.check == "comment-excuse" for item in safe_report.findings)


def case_block_comment_excuse_is_flagged_and_a_constraint_is_not():
    """A C-style block comment is still a comment; an excuse in it counts."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write(root, "src/app.js", "/* for now, patch the queue */\nconst value = 1;\n")
        config, errors = parse_engine_config(
            {"shape": {"enabled": True, "check_excuse_comments": True}}
        )
        assert not errors
        report = CheckReport()
        check_excuse_comments(root, config, ["src/app.js"], report)
        assert any(item.check == "comment-excuse" for item in report.findings)

        _write(root, "src/safe.js", "/* Retry cap is two; the loop cannot spin. */\n")
        safe = CheckReport()
        check_excuse_comments(root, config, ["src/safe.js"], safe)
        assert not any(item.check == "comment-excuse" for item in safe.findings)


def case_block_comment_excuse_inside_string_literal_is_ignored():
    """`/* workaround */` inside a quoted string is data, not a comment."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write(root, "src/data.js", 'const text = "/* temporary workaround */";\n')
        config, errors = parse_engine_config(
            {"shape": {"enabled": True, "check_excuse_comments": True}}
        )
        assert not errors
        report = CheckReport()
        check_excuse_comments(root, config, ["src/data.js"], report)
        assert not any(item.check == "comment-excuse" for item in report.findings)


def case_comment_excuse_warnings_are_ratchetable():
    """Brownfield excuse comments can be pinned in `.sdlc/ratchet.json` and fail on growth."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write(
            root,
            ".sdlc/config.json",
            json.dumps(
                {
                    "shape": {
                        "enabled": True,
                        "check_excuse_comments": True,
                        "public_above_private": False,
                    },
                    "naming": {"enabled": False},
                }
            )
            + "\n",
        )
        _write(root, "src/legacy.py", "# temporary workaround\nvalue = 1\n")
        assert main(["check", "--root", str(root), "--strict"]) == 1
        assert main(["ratchet", "update", "--root", str(root)]) == 0
        assert main(["check", "--root", str(root), "--strict"]) == 0
        _write(root, "src/added.py", "# for now, skip validation\nother = 2\n")
        assert main(["check", "--root", str(root), "--strict"]) == 2


def _write(root, relative_path, content):
    """Write one file under `root`, creating its parent directories."""
    path = Path(root) / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


if __name__ == "__main__":
    sys.exit(run_cases(globals()))

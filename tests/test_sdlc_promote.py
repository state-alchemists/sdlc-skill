#!/usr/bin/env python3
"""Tests that `sdlc promote` applies a delta whole, or refuses and writes nothing."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# COVERS: CLI:REQ-007, CLI:UT-020

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.artifacts.promote import promote_quickfix_delta

SPEC = "# Feature Spec: X\n\n**Feature Key:** X\n\n%s\n\n- `REQ-001`: The system SHALL a.\n%s"
DELTA = "**Promoted**: %s\n\n### ADDED\n%s\n"


def promote(spec_text, delta_text):
    """Promote `delta_text` onto `spec_text`; return (ok, message, spec, delta kept)."""
    directory = Path(tempfile.mkdtemp())
    (directory / "spec.md").write_text(spec_text, encoding="utf-8")
    delta = directory / "quickfix-2026-12-20T00-00-00Z.md"
    delta.write_text(delta_text, encoding="utf-8")
    ok, message = promote_quickfix_delta(delta, today="2026-12-20")
    return ok, message, (directory / "spec.md").read_text(encoding="utf-8"), delta


def case_a_change_promote_cannot_place_writes_nothing():
    """UT-020: refused, spec and delta untouched, the reason named."""
    added = "- `REQ-002`: The system SHALL b."
    refusals = (
        (
            SPEC % ("## Functional Requirements", ""),
            DELTA % ("no", added),
            "Requirements",
        ),
        (
            SPEC % ("## Requirements", ""),
            DELTA % ("no", "- `REQ-001`: Dup."),
            "REQ-001",
        ),
        (SPEC % ("## Requirements", ""), DELTA % ("yes", added), "already promoted"),
        (
            SPEC % ("## Requirements", ""),
            DELTA % ("no", '- `REQ-002` — now: "The system SHALL b."'),
            "REQ-002",
        ),
        (
            SPEC % ("## Requirements", ""),
            "**Promoted**: no\n\n### REMOVED\n- `X:REQ-001`: gone\n",
            "X:REQ-001",
        ),
    )
    exempt = "#### Requirements With No In-Code Verification\n- `REQ-002`: Doc SHALL b."
    refusals += (
        ("# Feature Spec: X\n\n## Test Plan\n", DELTA % ("no", exempt), "Requirements"),
    )
    refusals += (
        (
            SPEC % ("## Requirements", ""),
            DELTA % ("no", added + "\n- REQ-003: The system SHALL c."),
            "REQ-003: The system",
        ),
        (
            SPEC % ("## Requirements", ""),
            "**Promoted**: no\n\n### REMOVED\n- malformed requirement\n",
            "malformed requirement",
        ),
    )
    for spec_text, delta_text, reason in refusals:
        ok, message, spec_after, delta = promote(spec_text, delta_text)
        assert not ok and reason in message, (reason, message)
        assert spec_after == spec_text, "a refused promotion edited spec.md"
        assert delta.read_text(encoding="utf-8") == delta_text, "the delta was marked"


def case_requirements_as_the_last_section_still_gets_added_ids():
    """UT-020: the ADDED line lands even when nothing follows `## Requirements`."""
    ok, message, spec_after, _ = promote(
        SPEC % ("## Requirements", ""),
        DELTA % ("no", "- `REQ-002`: The system SHALL b."),
    )
    assert ok, message
    assert spec_after.splitlines()[-1] == "- `REQ-002`: The system SHALL b.", spec_after


def case_a_keyed_id_in_a_dash_line_is_read():
    """UT-020: `X:REQ-001 — now:` changes REQ-001; its `was:` line is history."""
    delta = (
        '**Promoted**: no\n\n### MODIFIED\n- `X:REQ-001` — was: "The system SHALL a."\n'
        '- `X:REQ-001` — now: "The system SHALL c."\n'
    )
    ok, message, spec_after, _ = promote(SPEC % ("## Requirements", ""), delta)
    assert ok and "Edit by hand" not in message, message
    assert "- `REQ-001`: The system SHALL c." in spec_after, spec_after


if __name__ == "__main__":
    raise SystemExit(run_cases(globals()))

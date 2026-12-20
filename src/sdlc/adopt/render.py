"""Turn an imported spec into the text of a draft `spec.md` that can be approved."""

# SPEC: .sdlc/specs/adopt-import/spec.md
# IMPLEMENTS: IMPORT:REQ-003, IMPORT:REQ-006

from __future__ import annotations

import re
from typing import List

from sdlc.adopt.model import ImportedSpec

KEY_LINE = re.compile(r"^\*\*Feature Key:\*\*\s*(\S+)", re.MULTILINE)
COMPLETION_FIELDS = (
    "- **Code Layout:** add a `## Code Layout` table when the code exists; "
    "none was imported, so none is checked.",
    "- **Test names:** fill the Test Name column of the Test Plan.",
    "- **Non-functional requirements:** none were imported; add an NFR table "
    "if the source had any.",
)


def build_imported_spec_text(skeleton: str, spec: ImportedSpec) -> str:
    """Return a draft holding only what the source supplied, plus what is left to write.

    The skeleton supplies the Feature Key. Nothing here uses a `{{` placeholder,
    so `sdlc spec approve` waits only for the Notes the author must clear.
    """
    key = KEY_LINE.search(skeleton)
    parts = [
        "# Feature Spec: %s\n\n**Feature Key:** %s\n**Status:** draft\n"
        "**Imported from:** %s\n"
        % (spec.name, key.group(1) if key else "", spec.source),
        _build_background(spec),
        "## Requirements\n\n" + _build_requirements(spec),
        "## Test Plan\n\n| ID | Req | Test Name | Scenario / Assertion |\n"
        "|----|-----|-----------|----------------------|\n" + _build_plan_rows(spec),
        "## Still to write\n*Added by `sdlc adopt import`; delete once done.*\n\n"
        + "\n".join(COMPLETION_FIELDS)
        + "\n",
        _build_aliases(spec),
    ]
    return "\n".join(part for part in parts if part)


def _build_requirements(spec: ImportedSpec) -> str:
    return "".join(
        "- `REQ-%03d`: %s\n" % (number, item.text)
        for number, item in enumerate(spec.requirements, 1)
    )


def _build_plan_rows(spec: ImportedSpec) -> str:
    rows = []
    for number, (indexes, scenario) in enumerate(spec.plan_rows, 1):
        requirements = ", ".join("REQ-%03d" % (index + 1) for index in indexes)
        rows.append(
            "| UT-%03d | %s |  | %s |\n"
            % (number, requirements, _get_escaped(scenario))
        )
    return "".join(rows)


def _build_background(spec: ImportedSpec) -> str:
    if not spec.background:
        return ""
    parts = ["## Background\n*Imported from %s, kept as written.*\n" % spec.source]
    for heading, body in spec.background:
        parts.append("### %s\n%s\n" % (heading, body))
    return "\n".join(parts)


def _build_aliases(spec: ImportedSpec) -> str:
    rows: List[str] = [
        "| REQ-%03d | %s | %s |"
        % (number, _get_escaped(item.original), _get_escaped(item.note))
        for number, item in enumerate(spec.requirements, 1)
    ]
    header = (
        "## Imported IDs\n*Where each requirement came from, and what the author "
        "must fix before approving. The validator ignores this section.*\n\n"
        "| ID | Original | Note |\n|----|----------|------|\n"
    )
    return header + "\n".join(rows) + "\n"


def _get_escaped(text: str) -> str:
    return text.replace("|", "\\|")

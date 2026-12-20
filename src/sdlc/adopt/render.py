"""Turn an imported spec into the text of a draft `spec.md`, beside the template's own."""

# SPEC: .sdlc/specs/adopt-import/spec.md
# IMPLEMENTS: IMPORT:REQ-003, IMPORT:REQ-006

from __future__ import annotations

import re
from typing import List

from sdlc.adopt.model import ImportedSpec

STATUS_LINE = re.compile(r"^\*\*Status:\*\*.*$", re.MULTILINE)
TITLE_LINE = re.compile(r"^# Feature Spec:.*$", re.MULTILINE)
TEMPLATE_REQUIREMENT = re.compile(r"^- `REQ-\d+` \(AC-NNN\):.*\n?", re.MULTILINE)
TEMPLATE_ROW = re.compile(r"^\| (?:UT|IT)-001 \|.*\n|^\| IT-001 \|.*\n", re.MULTILINE)


def build_imported_spec_text(skeleton: str, spec: ImportedSpec) -> str:
    """Return the skeleton with the imported requirements, plan rows and aliases in it."""
    text = TITLE_LINE.sub("# Feature Spec: %s" % spec.name, skeleton, count=1)
    text = STATUS_LINE.sub(
        lambda m: "%s\n**Imported from:** %s" % (m.group(0), spec.source), text, 1
    )
    requirements = "".join(
        "- `REQ-%03d`: %s\n" % (number, item.text)
        for number, item in enumerate(spec.requirements, 1)
    )
    text = TEMPLATE_REQUIREMENT.sub("", text)
    text = text.replace(
        "\n\n## Non-Functional", "\n" + requirements + "\n## Non-Functional", 1
    )
    text = TEMPLATE_ROW.sub("", text)
    text = text.rstrip("\n") + "\n" + _build_plan_rows(spec)
    text = _insert_background(text, spec)
    return text.rstrip("\n") + "\n\n" + _build_aliases(spec)


def _build_plan_rows(spec: ImportedSpec) -> str:
    rows = []
    for number, (index, scenario) in enumerate(spec.plan_rows, 1):
        requirement = "REQ-%03d" % (index + 1) if index is not None else ""
        rows.append(
            "| UT-%03d | %s |  | %s |\n" % (number, requirement, _get_escaped(scenario))
        )
    return "".join(rows)


def _insert_background(text: str, spec: ImportedSpec) -> str:
    if not spec.background:
        return text
    parts = ["## Background\n*Imported from %s, kept as written.*\n" % spec.source]
    for heading, body in spec.background:
        parts.append("### %s\n%s\n" % (heading, body))
    return text.replace(
        "## Requirements\n", "\n".join(parts) + "\n## Requirements\n", 1
    )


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

"""Read an OpenSpec `spec.md`: each requirement is one REQ, each scenario a plan row."""

# SPEC: .sdlc/specs/adopt-import/spec.md
# IMPLEMENTS: IMPORT:REQ-003, IMPORT:REQ-004

from __future__ import annotations

import re
from typing import List

from sdlc.adopt.model import ImportedSpec, build_requirement, build_flat_text

TITLE_PATTERN = re.compile(r"^#\s+(.+?)(?:\s+Specification)?\s*$", re.MULTILINE)
REQUIREMENT_PATTERN = re.compile(r"^###\s+Requirement:\s*(.+?)\s*$")
SCENARIO_PATTERN = re.compile(r"^####\s+Scenario:\s*(.+?)\s*$")


def parse_openspec_spec(text: str, source: str) -> ImportedSpec:
    """Return the imported spec for one OpenSpec `spec.md`."""
    title = TITLE_PATTERN.search(text)
    spec = ImportedSpec(
        name=title.group(1) if title else "Imported spec", source=source
    )
    purpose = _read_purpose(text.splitlines())
    if purpose:
        spec.background = [("Purpose", purpose)]
    sentence: List[str] = []
    scenario: List[str] = []
    scenario_name = ""
    title_of_requirement = ""

    def flush_scenario() -> None:
        if scenario_name and spec.requirements:
            body = "; ".join(build_flat_text(item) for item in scenario)
            spec.plan_rows.append(
                ((len(spec.requirements) - 1,), "%s: %s" % (scenario_name, body))
            )

    def flush_requirement() -> None:
        if title_of_requirement:
            spec.requirements.append(
                build_requirement(" ".join(sentence), title_of_requirement)
            )

    for line in text.splitlines():
        requirement = REQUIREMENT_PATTERN.match(line)
        found_scenario = SCENARIO_PATTERN.match(line)
        if requirement:
            flush_scenario()
            flush_requirement()
            title_of_requirement, sentence = requirement.group(1), []
            scenario_name, scenario = "", []
        elif found_scenario:
            if not scenario_name:
                flush_requirement()
                title_of_requirement = ""
            flush_scenario()
            scenario_name, scenario = found_scenario.group(1), []
        elif line.startswith("#"):
            continue
        elif scenario_name and line.strip().startswith("-"):
            scenario.append(line.strip().lstrip("- "))
        elif title_of_requirement and not scenario_name and line.strip():
            sentence.append(line.strip())
    flush_scenario()
    flush_requirement()
    return spec


def _read_purpose(lines: List[str]) -> str:
    """Return the text under `## Purpose`, up to the next heading."""
    body: List[str] = []
    inside = False
    for line in lines:
        if line.startswith("## "):
            inside = line[3:].strip().lower() == "purpose"
        elif inside:
            body.append(line)
    return "\n".join(body).strip()

"""Read a Spec Kit `spec.md`: each `FR-NNN` is one requirement; a scenario is a plan row or background."""

# SPEC: .sdlc/specs/adopt-import/spec.md
# IMPLEMENTS: IMPORT:REQ-003, IMPORT:REQ-004

from __future__ import annotations

import re
from typing import Dict, List, Tuple

from sdlc.adopt.model import ImportedSpec, build_requirement, build_flat_text

TITLE_PATTERN = re.compile(
    r"^#\s+(?:Feature Specification:\s*)?(.+?)\s*$", re.MULTILINE
)
FR_PATTERN = re.compile(r"^-\s+\*\*(FR-\d+)\*\*:\s*(.*)$")
STORY_PATTERN = re.compile(r"^###\s+User Story\s+(\d+)\b.*$")
SCENARIO_PATTERN = re.compile(r"^\d+\.\s+(.*\*\*Given\*\*.*)$")
STORY_REFERENCE_PATTERN = re.compile(r"\b(?:User Story|Story|US)\s*(\d+)\b")
SCENARIOS_HEADING = "Acceptance scenarios (map to REQs while reviewing)"
# Sections kept verbatim under Background. The scenarios and the FR list are not.
KEPT_HEADINGS = ("edge cases", "key entities", "measurable outcomes", "assumptions")
SUFFIX_PATTERN = re.compile(r"\s*\*\(.*\)\*\s*$")


def parse_speckit_spec(text: str, source: str) -> ImportedSpec:
    """Return the imported spec for one Spec Kit `spec.md`."""
    title = TITLE_PATTERN.search(text)
    spec = ImportedSpec(
        name=title.group(1) if title else "Imported spec", source=source
    )
    story = ""
    scenarios: List[Tuple[str, str]] = []
    for line in text.splitlines():
        found_story = STORY_PATTERN.match(line)
        if found_story:
            story = found_story.group(1)
        requirement = FR_PATTERN.match(line)
        if requirement:
            spec.requirements.append(
                build_requirement(
                    _apply_must_to_shall(requirement.group(2)), requirement.group(1)
                )
            )
        scenario = SCENARIO_PATTERN.match(line)
        if scenario:
            scenarios.append((story, build_flat_text(scenario.group(1))))
    spec.background = _read_background(text)
    _apply_scenarios(spec, scenarios)
    return spec


def _apply_scenarios(spec: ImportedSpec, scenarios: List[Tuple[str, str]]) -> None:
    """Link a scenario to the requirements its story names, else keep it as background.

    Spec Kit does not tie a story to requirements, so a row with no requirement
    would read as covering nothing. Those scenarios go under Background, in the
    author's words, for the author to map while reviewing.
    """
    by_story: Dict[str, List[int]] = {}
    for index, item in enumerate(spec.requirements):
        for story in STORY_REFERENCE_PATTERN.findall(item.text):
            by_story.setdefault(story, []).append(index)
    unmapped: List[str] = []
    for story, text in scenarios:
        label = "Story %s: %s" % (story, text)
        if story in by_story:
            spec.plan_rows.append((tuple(by_story[story]), label))
        else:
            unmapped.append("- " + label)
    if unmapped:
        spec.background.append((SCENARIOS_HEADING, "\n".join(unmapped)))


def _apply_must_to_shall(text: str) -> str:
    """`MUST NOT` becomes `SHALL NOT` and `MUST` becomes `SHALL`; nothing else changes."""
    return re.sub(r"\bMUST\b", "SHALL", text)


def _read_background(text: str) -> List[Tuple[str, str]]:
    """Return the story descriptions, then the kept sections, verbatim."""
    stories: List[str] = []
    kept: List[Tuple[str, str]] = []
    heading = ""
    body: List[str] = []
    for line in text.splitlines() + ["## "]:
        if not (line.startswith("## ") or line.startswith("### ")):
            body.append(line)
            continue
        content = "\n".join(body).strip()
        if STORY_PATTERN.match("### " + heading) and content:
            stories.append("%s: %s" % (heading, content.splitlines()[0].strip()))
        elif heading.lower() in KEPT_HEADINGS and content:
            kept.append((heading, content))
        heading = SUFFIX_PATTERN.sub("", line.lstrip("#")).strip()
        body = []
    stories_section = [("User stories", "\n".join("- " + item for item in stories))]
    return (stories_section if stories else []) + kept

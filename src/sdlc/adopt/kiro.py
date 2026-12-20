"""Read a Kiro `requirements.md`: each numbered acceptance criterion is one requirement."""

# SPEC: .sdlc/specs/adopt-import/spec.md
# IMPLEMENTS: IMPORT:REQ-003, IMPORT:REQ-004

from __future__ import annotations

import re
from typing import List, Tuple

from sdlc.adopt.model import ImportedSpec, build_requirement

TITLE_PATTERN = re.compile(r"^#\s+(?:Requirements?:\s*)?(.+?)\s*$", re.MULTILINE)
REQUIREMENT_HEADING = re.compile(r"^###\s+Requirement\s+(\d+)\s*:?\s*(.*)$")
CRITERION_PATTERN = re.compile(r"^(\d+)\.\s+(.*)$")
STORY_PATTERN = re.compile(r"^\*\*User Story:\*\*\s*(.*)$")
WHEN_THEN_PATTERN = re.compile(r"^(WHEN\b[^,]*,)\s+THEN\s+", re.IGNORECASE)


def parse_kiro_spec(text: str, source: str) -> ImportedSpec:
    """Return the imported spec for one Kiro `requirements.md`."""
    title = TITLE_PATTERN.search(text)
    spec = ImportedSpec(
        name=title.group(1) if title else "Imported spec", source=source
    )
    stories: List[str] = []
    number = ""
    criterion: List[str] = []
    criterion_id = ""
    lines = text.splitlines()

    def flush() -> None:
        if criterion_id and criterion:
            joined = " ".join(" ".join(criterion).split())
            spec.requirements.append(
                build_requirement(_apply_then_removal(joined), criterion_id)
            )

    for line in lines:
        heading = REQUIREMENT_HEADING.match(line)
        if heading:
            flush()
            criterion, criterion_id = [], ""
            number = heading.group(1)
            continue
        item = CRITERION_PATTERN.match(line)
        if item and number:
            flush()
            criterion = [item.group(2)]
            criterion_id = "%s.%s" % (number, item.group(1))
        elif criterion and line.strip() and not line.startswith("#"):
            criterion.append(line.strip())
        elif criterion and (not line.strip() or line.startswith("#")):
            flush()
            criterion, criterion_id = [], ""
        story = STORY_PATTERN.match(line)
        if story and number:
            stories.append("Requirement %s: %s" % (number, story.group(1)))
    flush()
    spec.background = _read_background(lines, stories)
    return spec


def _apply_then_removal(text: str) -> str:
    """`WHEN x, THEN y SHALL z` becomes `WHEN x, y SHALL z`; nothing else changes."""
    return WHEN_THEN_PATTERN.sub(r"\1 ", text)


def _read_background(lines: List[str], stories: List[str]) -> List[Tuple[str, str]]:
    """Return the Introduction and Glossary sections verbatim, then the user stories."""
    sections: List[Tuple[str, str]] = []
    wanted = ("introduction", "glossary")
    current = ""
    body: List[str] = []
    for line in lines + ["## "]:
        if line.startswith("## "):
            if current in wanted and "".join(body).strip():
                sections.append((current.capitalize(), "\n".join(body).strip()))
            current = line[3:].strip().lower()
            body = []
        elif not line.startswith("### "):
            body.append(line)
        else:
            current = ""
    if stories:
        sections.append(("User stories", "\n".join("- " + item for item in stories)))
    return sections

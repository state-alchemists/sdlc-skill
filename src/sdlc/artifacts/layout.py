"""Parser for `## Code Layout` tables inside feature `spec.md` files."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-004, CLI:NFR-001

from __future__ import annotations

import re
from typing import Dict, List


def get_code_layout_dependencies(spec_text: str) -> Dict[str, List[str]]:
    """Return mapping of declared `Code Layout` path -> list of backticked `Depends on` entries."""
    section_lines = _extract_code_layout_section(spec_text)
    if not section_lines:
        return {}
    deps_by_path: Dict[str, List[str]] = {}
    for line in section_lines:
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if len(cells) < 3 or _is_table_header_or_separator(cells[0]):
            continue
        match = BACKTICK_PATH_PATTERN.search(cells[0])
        if not match:
            continue
        declared = _normalize_declared_path(match.group(1))
        if not declared:
            continue
        deps = [
            _normalize_declared_path(dep)
            for dep in BACKTICK_PATH_PATTERN.findall(cells[2])
            if _normalize_declared_path(dep)
        ]
        deps_by_path[declared] = deps
    return deps_by_path


HEADING_PATTERN = re.compile(r"^(#{2,6})\s+(.+?)\s*$")
BACKTICK_PATH_PATTERN = re.compile(r"`([^`]+)`")
CODE_FENCE_PATTERN = re.compile(r"^\s*```")


def get_code_layout_paths(spec_text: str) -> List[str]:
    """Return normalized backticked paths from the first column of `## Code Layout`."""
    section_lines = _extract_code_layout_section(spec_text)
    if not section_lines:
        return []
    paths: List[str] = []
    for line in section_lines:
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if not cells or _is_table_header_or_separator(cells[0]):
            continue
        match = BACKTICK_PATH_PATTERN.search(cells[0])
        if not match:
            continue
        normalized = _normalize_declared_path(match.group(1))
        if normalized and normalized not in paths:
            paths.append(normalized)
    return paths


def is_path_covered_by_layout(relative_path: str, declared_paths: List[str]) -> bool:
    """Whether `relative_path` matches a declared file or sits inside a declared dir."""
    norm_path = relative_path.replace("\\", "/").lstrip("./")
    for declared in declared_paths:
        if declared.endswith("/"):
            if norm_path.startswith(declared):
                return True
        elif norm_path == declared:
            return True
    return False


def _extract_code_layout_section(spec_text: str) -> List[str]:
    in_fence = False
    in_section = False
    section_level = 0
    collected: List[str] = []
    for line in spec_text.splitlines():
        if CODE_FENCE_PATTERN.match(line):
            in_fence = not in_fence
            if in_section:
                collected.append(line)
            continue
        if in_fence:
            if in_section:
                collected.append(line)
            continue
        heading = HEADING_PATTERN.match(line)
        if heading:
            level = len(heading.group(1))
            title = heading.group(2).strip().lower()
            if in_section and level <= section_level:
                break
            if title == "code layout":
                in_section = True
                section_level = level
                continue
        if in_section:
            collected.append(line)
    return collected


def _is_table_header_or_separator(first_cell: str) -> bool:
    lowered = first_cell.lower()
    if lowered in ("path", "directory", "file", "module"):
        return True
    return bool(re.match(r"^:?-{2,}:?$", first_cell))


def _normalize_declared_path(raw: str) -> str:
    cleaned = raw.strip().replace("\\", "/").lstrip("./")
    if not cleaned or cleaned.startswith("{{") or ".." in cleaned.split("/"):
        return ""
    return cleaned

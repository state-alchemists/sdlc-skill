"""Add rows to a spec's `## Test Plan` table, each after the last row of its kind."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-007

from __future__ import annotations

import re
from typing import Dict, List, Tuple


class PlanTableError(ValueError):
    """A row the Test Plan has no place for."""


def add_test_rows(lines: List[str], tests: List[Tuple[str, str, str]]) -> List[str]:
    """Put each new row after the last Test Plan row of its kind, or the last row."""
    for test_id, name, requirements in tests:
        rows, header = _find_plan_rows(lines)
        if any(lines[i].split("|")[1].strip() == test_id for i in rows):
            raise PlanTableError("%s already in the Test Plan" % test_id)
        if not rows:
            raise PlanTableError("no Test Plan table to add %s to" % test_id)
        kind = test_id.split("-")[0] + "-"
        same = [i for i in rows if lines[i].split("|")[1].strip().startswith(kind)]
        position = (same or rows)[-1] + 1
        lines.insert(
            position, _build_row(lines[header[position]], test_id, name, requirements)
        )
    return lines


def _find_plan_rows(lines: List[str]) -> Tuple[List[int], Dict[int, int]]:
    """Return the Test Plan row indexes, and the header index over each insert point."""
    rows: List[int] = []
    header: Dict[int, int] = {}
    in_plan, current = False, -1
    for index, line in enumerate(lines):
        if line.startswith("## "):
            in_plan = line.strip().lower() == "## test plan"
            continue
        if not in_plan or not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if re.match(r"^(?:UT|IT|E2E|PBT)-", cells[0]):
            rows.append(index)
            header[index + 1] = current
        elif cells[0].lower() == "id":
            current = index
    return rows, header


def _build_row(header_line: str, test_id: str, name: str, requirements: str) -> str:
    cells = []
    for title in [cell.strip().lower() for cell in header_line.strip("|").split("|")]:
        if title == "id":
            cells.append(test_id)
        elif title.startswith("req"):
            cells.append(requirements)
        elif "test" in title:
            cells.append("`%s`" % name if name else "")
        else:
            cells.append("")
    return "| %s |" % " | ".join(cells)

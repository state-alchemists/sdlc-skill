"""The one reading of a spec's `**Status:**` line: draft or approved."""

# SPEC: .sdlc/specs/spec-status/spec.md
# IMPLEMENTS: SPECSTATUS:REQ-001, SPECSTATUS:REQ-002, SPECSTATUS:REQ-003, SPECSTATUS:REQ-008

from __future__ import annotations

import datetime
import re
from typing import Any, Dict, List, Optional

STATUS_DRAFT = "draft"
STATUS_APPROVED = "approved"
STATUS_LINE_PATTERN = re.compile(r"^[ \t]*\*\*Status:\*\*[ \t]*(.*?)[ \t]*$", re.M)
STATUS_VALUE_PATTERN = re.compile(
    r"^(?:(?P<draft>draft)|(?P<approved>approved)(?: (?P<date>\d{4}-\d{2}-\d{2}))?)$"
)
STATUS_ALLOWED_VALUES = "draft, approved, or approved YYYY-MM-DD"


def read_spec_status(text: str) -> Dict[str, Any]:
    """Read the first `**Status:**` line of a spec whose code fences are blanked.

    Returns `status`, `approved_on` and `status_error`. No line means
    `approved`, so a spec written before the line existed is enforced as it
    always was. A malformed line also reads as `approved`, with `status_error`
    set: an unreadable status must never switch the code check off.
    """
    line_match = STATUS_LINE_PATTERN.search(text)
    if line_match is None:
        return _build_status(STATUS_APPROVED)
    line_number = text.count("\n", 0, line_match.start()) + 1
    value_match = STATUS_VALUE_PATTERN.match(line_match.group(1))
    approved_on = value_match.group("date") if value_match else None
    if value_match and not _is_real_date(approved_on):
        value_match = None
    if value_match is None:
        return _build_status(
            STATUS_APPROVED,
            error="Line %d reads '**Status:** %s'; the allowed values are %s."
            % (line_number, line_match.group(1), STATUS_ALLOWED_VALUES),
            line=line_number,
        )
    if value_match.group("draft"):
        return _build_status(STATUS_DRAFT, line=line_number)
    return _build_status(STATUS_APPROVED, approved_on, line=line_number)


def get_spec_summaries(
    specs_by_slug: Dict[str, Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """List each parsed spec's slug, Feature Key, status and approval date."""
    return [
        {
            "slug": slug,
            "key": spec["feature_key"],
            "status": spec["status"],
            "approved_on": spec["approved_on"],
        }
        for slug, spec in sorted(specs_by_slug.items())
    ]


def _build_status(
    status: str,
    approved_on: Optional[str] = None,
    error: Optional[str] = None,
    line: int = 0,
) -> Dict[str, Any]:
    return {
        "status": status,
        "approved_on": approved_on,
        "status_error": error,
        "status_line": line,
    }


def _is_real_date(value: Optional[str]) -> bool:
    if value is None:
        return True
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True

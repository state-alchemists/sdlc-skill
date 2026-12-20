"""`sdlc status --feature <slug>`: a new spec or a delta, the next free ID, the key."""

# SPEC: .sdlc/specs/project-status/spec.md
# IMPLEMENTS: STATUS:REQ-007

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from sdlc.artifacts.keys import create_feature_slug, get_claimed_keys
from sdlc.artifacts.promote import PROMOTED_HEADER_PATTERN, parse_quickfix_delta

REQUIREMENT_NUMBER_PATTERN = re.compile(r"\bREQ-(\d+)\b")


def get_feature_status(
    root: Path, raw_slug: str, specs: Dict[str, Dict[str, Any]]
) -> Dict[str, Optional[str]]:
    """Report whether `raw_slug` takes a new spec or a delta, its key and next ID."""
    slug = create_feature_slug(raw_slug)
    spec = specs.get(slug)
    numbers: List[int] = []
    if spec is not None:
        numbers += [
            int(match)
            for requirement_id in list(spec["active_ids"]) + list(spec["removed_ids"])
            for match in REQUIREMENT_NUMBER_PATTERN.findall(requirement_id)
        ]
        numbers += _read_unpromoted_delta_numbers(Path(spec["path"]).parent)
    key_by_slug = {claimed: key for key, claimed in get_claimed_keys(root).items()}
    return {
        "slug": slug,
        "applies": "spec" if spec is None else "delta",
        "key": spec["feature_key"] if spec is not None else key_by_slug.get(slug),
        "next_req": "REQ-%03d" % (max(numbers, default=0) + 1),
    }


def _read_unpromoted_delta_numbers(spec_directory: Path) -> List[int]:
    """Return the REQ numbers ADDED by the unpromoted deltas beside a spec."""
    numbers: List[int] = []
    for delta_path in sorted(spec_directory.glob("quickfix-*.md")):
        text = delta_path.read_text(encoding="utf-8", errors="replace")
        header = PROMOTED_HEADER_PATTERN.search(text)
        if header is None or not header.group(2).strip().lower().startswith("no"):
            continue
        changes = parse_quickfix_delta(text)
        for line in changes.added + changes.added_exempt:
            numbers += [int(m) for m in REQUIREMENT_NUMBER_PATTERN.findall(line)[:1]]
    return numbers

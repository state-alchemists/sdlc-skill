"""ID ranges: read `REQ-001..005` as five IDs, and write consecutive IDs back as one."""

# SPEC: .sdlc/specs/validator/spec.md
# IMPLEMENTS: VAL:REQ-031, VAL:REQ-032, VAL:REQ-035, VAL:REQ-036

from __future__ import annotations

import re
from typing import Iterable, List, Optional, Tuple

RANGE_LIMIT = 1000
MINIMUM_RANGE_RUN = 3
ID_PATTERN = re.compile(r"^([A-Z][A-Z0-9]*)-([A-Z]?)(\d+)$")
RANGE_IN_TEXT_PATTERN = re.compile(r"\b([A-Z][A-Z0-9]*-[A-Z]?\d+)\.\.(\d+)\b")
# The order the shipped headers already use: requirements, then tests.
PREFIX_ORDER = ("REQ", "NFR", "UT", "IT", "E2E", "PBT")


def get_range_ids(first: str, last: str) -> Optional[List[str]]:
    """Return the IDs from `first` to digits `last`, inclusive, or None when invalid.

    Invalid means: `first` is not an ID, `last` is not digits, `last` is below the
    start, or the span reaches RANGE_LIMIT IDs. Zero padding follows `first`.
    """
    match = ID_PATTERN.match(first)
    if not match or not last.isdigit():
        return None
    prefix, letter, digits = match.groups()
    start, end = int(digits), int(last)
    if not 0 <= end - start < RANGE_LIMIT:
        return None
    return [
        "%s-%s%0*d" % (prefix, letter, len(digits), n) for n in range(start, end + 1)
    ]


def get_text_with_ranges_expanded(text: str) -> str:
    """Replace each valid `REQ-001..003` in `text` with its IDs, line count unchanged."""

    def expand(match: "re.Match[str]") -> str:
        ids = get_range_ids(match.group(1), match.group(2))
        return " ".join(ids) if ids else match.group(0)

    return RANGE_IN_TEXT_PATTERN.sub(expand, text)


def build_id_tokens(ids: Iterable[str]) -> List[str]:
    """Sort `KEY:REQ-001` style IDs, drop repeats, and join runs into ranges.

    A run of three or more consecutive IDs of one key, prefix, letter and digit
    width becomes `KEY:REQ-001..005`; shorter runs stay listed.
    """
    parsed = sorted({_parse(item) for item in ids})
    tokens: List[str] = []
    run: List[Tuple[str, str, str, str, int]] = []
    for item in parsed + [None]:  # type: ignore[list-item]
        if run and item is not None and _is_next_in_run(run[-1], item):
            run.append(item)
            continue
        tokens += _write_run(run)
        run = [item] if item is not None else []
    return tokens


def _parse(identifier: str) -> Tuple[str, str, str, str, int]:
    key, _, bare = identifier.rpartition(":")
    prefix, letter, digits = ID_PATTERN.match(bare).groups()  # type: ignore[union-attr]
    rank = PREFIX_ORDER.index(prefix) if prefix in PREFIX_ORDER else len(PREFIX_ORDER)
    return key, "%02d%s" % (rank, prefix), letter, digits, int(digits)


def _is_next_in_run(last: Tuple[str, str, str, str, int], item) -> bool:
    return (
        last[:3] == item[:3] and len(last[3]) == len(item[3]) and item[4] == last[4] + 1
    )


def _write_run(run) -> List[str]:
    if not run:
        return []
    key, ranked, letter, digits, _ = run[0]
    prefix = ranked[2:]
    head = "%s%s-%s%s" % (key + ":" if key else "", prefix, letter, digits)
    if len(run) < MINIMUM_RANGE_RUN:
        return [
            "%s%s-%s%s" % (key + ":" if key else "", prefix, letter, item[3])
            for item in run
        ]
    return ["%s..%s" % (head, run[-1][3])]

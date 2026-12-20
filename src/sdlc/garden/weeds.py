"""Weed records: one correction, the gate that prevents it, and its status."""

# SPEC: .sdlc/specs/garden/spec.md
# IMPLEMENTS: GARDEN:REQ-001, GARDEN:REQ-002, GARDEN:REQ-003, GARDEN:REQ-004, GARDEN:REQ-005

from __future__ import annotations

import datetime
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

WEEDS_RELATIVE_PATH = ".sdlc/weeds.json"
WEED_ID_PATTERN = re.compile(r"^WEED-(\d+)$")
OPEN = "open"
PRUNED = "pruned"
STATUSES = (OPEN, PRUNED)


@dataclass
class Weed:
    weed_id: str
    symptom: str
    evidence: str
    gate: str
    status: str
    opened: str
    closed: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.weed_id,
            "symptom": self.symptom,
            "evidence": self.evidence,
            "gate": self.gate,
            "status": self.status,
            "opened": self.opened,
            "closed": self.closed,
        }


def load_weeds(root: Path) -> Tuple[List[Weed], List[str]]:
    """Read `.sdlc/weeds.json`; return the weeds and any format errors."""
    path = Path(root) / WEEDS_RELATIVE_PATH
    if not path.is_file():
        return [], []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return [], ["Cannot read %s: %s" % (WEEDS_RELATIVE_PATH, error)]
    if not isinstance(raw, dict) or not isinstance(raw.get("weeds"), list):
        return [], [
            "%s must hold a JSON object with a 'weeds' list." % WEEDS_RELATIVE_PATH
        ]
    weeds: List[Weed] = []
    errors: List[str] = []
    for index, entry in enumerate(raw["weeds"]):
        weed = _parse_weed(entry, index)
        if isinstance(weed, str):
            errors.append(weed)
        else:
            weeds.append(weed)
    return weeds, errors


def save_weeds(root: Path, weeds: List[Weed]) -> None:
    """Write the register atomically, creating `.sdlc/` when needed."""
    path = Path(root) / WEEDS_RELATIVE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    payload = {"weeds": [weed.to_dict() for weed in weeds]}
    temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.replace(str(temporary), str(path))


def add_weed(
    root: Path,
    symptom: str,
    evidence: str,
    gate: str,
    today: Optional[str] = None,
) -> Tuple[Optional[Weed], str]:
    """Append one open weed; refuse a missing field or a repeated symptom."""
    cleaned = (symptom.strip(), evidence.strip(), gate.strip())
    if not all(cleaned):
        return None, "A weed needs a symptom, evidence, and the gate that prevents it."
    symptom, evidence, gate = cleaned
    weeds, errors = load_weeds(root)
    if errors:
        return None, " ".join(errors)
    existing = _find_by_symptom(weeds, symptom)
    if existing is not None:
        return (
            existing,
            "%s already records that symptom; nothing written." % existing.weed_id,
        )
    weed = Weed(
        weed_id=_get_next_weed_id(weeds),
        symptom=symptom,
        evidence=evidence,
        gate=gate,
        status=OPEN,
        opened=today or _get_today(),
    )
    weeds.append(weed)
    save_weeds(root, weeds)
    return weed, "Added %s (%s) for '%s'." % (weed.weed_id, OPEN, symptom)


def close_weed(
    root: Path, weed_id: str, today: Optional[str] = None
) -> Tuple[bool, str]:
    """Mark a weed pruned; closing an already-pruned weed is a no-op success."""
    weeds, errors = load_weeds(root)
    if errors:
        return False, " ".join(errors)
    for weed in weeds:
        if weed.weed_id != weed_id:
            continue
        if weed.status == PRUNED:
            return True, "%s is already pruned." % weed_id
        weed.status = PRUNED
        weed.closed = today or _get_today()
        save_weeds(root, weeds)
        return True, "Closed %s (%s)." % (weed_id, PRUNED)
    return False, "Unknown weed '%s'; nothing to close." % weed_id


def list_weeds(
    root: Path, status: Optional[str] = None
) -> Tuple[List[Weed], List[str]]:
    """Return weeds, optionally filtered to one status."""
    weeds, errors = load_weeds(root)
    if status:
        weeds = [weed for weed in weeds if weed.status == status]
    return weeds, errors


def report_garden_debt(root: Path, report: Any) -> None:
    """Report open weeds as INFO, and a malformed register as a WARNING."""
    path = Path(root) / WEEDS_RELATIVE_PATH
    if not path.is_file():
        return
    weeds, errors = load_weeds(root)
    for error in errors:
        report.add_warning(
            "garden-debt",
            error,
            WEEDS_RELATIVE_PATH,
            "repair .sdlc/weeds.json, or list it with `sdlc weed list` to see what "
            "parses",
        )
    if errors:
        return
    open_count = len([weed for weed in weeds if weed.status == OPEN])
    if open_count:
        report.add_info(
            "garden-debt",
            "%d open weed(s) in %s — run `sdlc weed list`."
            % (open_count, WEEDS_RELATIVE_PATH),
            WEEDS_RELATIVE_PATH,
        )


def _parse_weed(entry: Any, index: int) -> Any:
    """Return a Weed, or an error string naming the offending entry."""
    if not isinstance(entry, dict):
        return "Weed #%d must be a JSON object." % (index + 1)
    missing = [
        key
        for key in ("id", "symptom", "evidence", "gate", "status", "opened")
        if not isinstance(entry.get(key), str) or not entry[key].strip()
    ]
    if missing:
        return "Weed #%d is missing %s." % (index + 1, ", ".join(missing))
    if entry["status"] not in STATUSES:
        return "Weed #%d has unknown status '%s'." % (index + 1, entry["status"])
    closed = entry.get("closed")
    return Weed(
        weed_id=entry["id"],
        symptom=entry["symptom"],
        evidence=entry["evidence"],
        gate=entry["gate"],
        status=entry["status"],
        opened=entry["opened"],
        closed=closed if isinstance(closed, str) else None,
    )


def _find_by_symptom(weeds: List[Weed], symptom: str) -> Optional[Weed]:
    """Return the weed recording this symptom, ignoring case, or None."""
    target = symptom.casefold()
    for weed in weeds:
        if weed.symptom.casefold() == target:
            return weed
    return None


def _get_next_weed_id(weeds: List[Weed]) -> str:
    """Return the next sequential id, never reusing a recorded one."""
    numbers = [
        int(match.group(1))
        for match in (WEED_ID_PATTERN.match(weed.weed_id) for weed in weeds)
        if match
    ]
    return "WEED-%03d" % (max(numbers) + 1 if numbers else 1)


def _get_today() -> str:
    return datetime.date.today().isoformat()

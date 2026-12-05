"""Slugification and atomic Feature Key claims under `.sdlc/keys/`."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-007, CLI:NFR-001

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Dict, Tuple

SLUG_DROP_PATTERN = re.compile(r"[^a-z0-9-]+")
SLUG_DASH_PATTERN = re.compile(r"-+")
FEATURE_KEY_PATTERN = re.compile(r"^[A-Z][A-Z0-9_-]*$")
SPEC_KEY_PATTERN = re.compile(
    r"^\*{0,2}Feature Key:\*{0,2}\s*`?([A-Za-z0-9_-]+)`?", re.MULTILINE
)


def create_feature_slug(raw_name: str) -> str:
    """Convert free-text feature name to canonical kebab-case slug."""
    normalized = raw_name.strip().lower().replace("_", "-").replace(" ", "-")
    cleaned = SLUG_DROP_PATTERN.sub("", normalized)
    return SLUG_DASH_PATTERN.sub("-", cleaned).strip("-")


def is_valid_feature_key(feature_key: str) -> bool:
    """Whether `feature_key` matches `[A-Z][A-Z0-9_-]*`."""
    return bool(FEATURE_KEY_PATTERN.match(feature_key))


def get_claimed_keys(root: Path) -> Dict[str, str]:
    """Return mapping of Feature Key -> feature slug from keys/ and specs/."""
    claims: Dict[str, str] = {}
    keys_dir = root / ".sdlc" / "keys"
    if keys_dir.is_dir():
        for entry in sorted(keys_dir.iterdir()):
            if entry.is_file():
                claims[entry.name] = entry.read_text(encoding="utf-8").strip()
    specs_dir = root / ".sdlc" / "specs"
    if specs_dir.is_dir():
        for spec_file in sorted(specs_dir.glob("*/spec.md")):
            key = _extract_spec_key(spec_file)
            if key and key not in claims:
                claims[key] = spec_file.parent.name
    return claims


def claim_feature_key(root: Path, feature_key: str, raw_slug: str) -> Tuple[bool, str]:
    """Atomically create `.sdlc/keys/<KEY>` for `slug`, failing on collision."""
    slug = create_feature_slug(raw_slug)
    if not slug:
        return False, "Feature slug cannot be empty."
    if not is_valid_feature_key(feature_key):
        return (
            False,
            "Invalid Feature Key '%s'; must match [A-Z][A-Z0-9_-]*." % feature_key,
        )
    existing = get_claimed_keys(root)
    if feature_key in existing:
        owner = existing[feature_key]
        if owner == slug:
            return True, "Feature Key '%s' already claimed for '%s'." % (
                feature_key,
                slug,
            )
        return (
            False,
            "Feature Key '%s' is already claimed by '%s'." % (feature_key, owner),
        )
    keys_dir = root / ".sdlc" / "keys"
    keys_dir.mkdir(parents=True, exist_ok=True)
    claim_path = keys_dir / feature_key
    try:
        fd = os.open(str(claim_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(slug + "\n")
    except FileExistsError:
        return False, "Feature Key '%s' was claimed concurrently." % feature_key
    return True, "Claimed Feature Key '%s' for '%s' at .sdlc/keys/%s." % (
        feature_key,
        slug,
        feature_key,
    )


def _extract_spec_key(spec_path: Path) -> str:
    try:
        text = spec_path.read_text(encoding="utf-8")
    except OSError:
        return ""
    match = SPEC_KEY_PATTERN.search(text)
    return match.group(1) if match else ""

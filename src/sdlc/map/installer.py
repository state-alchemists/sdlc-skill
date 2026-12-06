"""Install the map asset bundle into `.sdlc/map/` without overwriting a file."""

# SPEC: .sdlc/specs/map/spec.md
# IMPLEMENTS: MAP:REQ-001, MAP:REQ-004, MAP:REQ-005

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Tuple

from sdlc.config.loader import get_bundled_assets_root

MAP_RELATIVE_PATH = ".sdlc/map"
PAGES_RELATIVE_PATH = ".sdlc/map/pages"


@dataclass
class MapInitResult:
    copied: List[str] = field(default_factory=list)
    skipped: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "copied": self.copied,
            "skipped": self.skipped,
            "errors": self.errors,
        }


def get_map_assets_root() -> Path:
    """Return the map bundle shipped inside the installed package."""
    return get_bundled_assets_root() / "map"


def run_map_installation(root: Path, dry_run: bool = False) -> MapInitResult:
    """Copy every missing map file into `.sdlc/map/`; never replace one."""
    result = MapInitResult()
    assets_root = get_map_assets_root()
    if not assets_root.is_dir():
        result.errors.append(
            "Map bundle missing from the installed package at %s; "
            "reinstall with `pipx install zrb-sdlc-skill`." % assets_root
        )
        return result
    for source, relative in _get_asset_files(assets_root):
        _copy_if_missing(source, root / relative, relative, dry_run, result)
    if not dry_run:
        (root / PAGES_RELATIVE_PATH).mkdir(parents=True, exist_ok=True)
    return result


def _get_asset_files(assets_root: Path) -> List[Tuple[Path, str]]:
    """Every asset and the project-relative path it installs to."""
    files: List[Tuple[Path, str]] = [
        (assets_root / "MAP.md", ".sdlc/map/MAP.md"),
        (assets_root / "map.json", ".sdlc/map/map.json"),
    ]
    for template in sorted((assets_root / "templates").glob("*.md")):
        files.append((template, ".sdlc/map/templates/%s" % template.name))
    for script in sorted((assets_root / "scripts").glob("*.py")):
        files.append((script, ".sdlc/map/scripts/%s" % script.name))
    return files


def _copy_if_missing(
    source: Path, destination: Path, relative: str, dry_run: bool, result: MapInitResult
) -> None:
    """Copy one file unless it exists; record which happened."""
    if not source.is_file():
        return
    if destination.exists():
        result.skipped.append(relative)
        return
    if not dry_run:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(source), str(destination))
    result.copied.append(relative)

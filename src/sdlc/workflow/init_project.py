"""Project scaffolding: copy the package's asset bundle into `.sdlc/` once."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-001, CLI:REQ-010, CLI:NFR-001, STATUS:REQ-010

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

from sdlc.config.loader import detect_project_stack, get_bundled_assets_root
from sdlc.status.foreign import find_foreign_layouts
from sdlc.traceability.base import Report
from sdlc.traceability.config import load_config

# The step after scaffolding beside a foreign layout (STATUS:REQ-010).
ADOPT_STEP = "/sdlc-adopt"


@dataclass
class InitResult:
    copied: List[str] = field(default_factory=list)
    skipped: List[str] = field(default_factory=list)
    stack: Dict[str, List[str]] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)
    foreign: List[Dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return {
            "copied": self.copied,
            "skipped": self.skipped,
            "stack": self.stack,
            "errors": self.errors,
            "foreign": self.foreign,
            "next": ADOPT_STEP if self.foreign else None,
        }


def run_init_scaffolding(root: Path, dry_run: bool = False) -> InitResult:
    """Install missing `.sdlc/` files without overwriting any project-owned file."""
    result = InitResult(stack=detect_project_stack(root))
    result.foreign = find_foreign_layouts(str(root), load_config(str(root), Report()))
    assets_root = get_bundled_assets_root()
    if not assets_root.is_dir():
        result.errors.append(
            "Asset bundle missing from the installed package at %s; "
            "reinstall with `pipx install zrb-sdlc-skill`." % assets_root
        )
        return result
    _copy_conventions(assets_root, root, dry_run, result)
    _copy_templates(assets_root, root, dry_run, result)
    return result


def _copy_conventions(
    assets_root: Path, root: Path, dry_run: bool, result: InitResult
) -> None:
    for name in ("CONVENTIONS.md", "ANNOTATION.md", "config.json"):
        _copy_if_missing(
            assets_root / name,
            root / ".sdlc" / name,
            ".sdlc/%s" % name,
            dry_run,
            result,
        )


def _copy_templates(
    assets_root: Path, root: Path, dry_run: bool, result: InitResult
) -> None:
    templates_dir = assets_root / "templates"
    if not templates_dir.is_dir():
        return
    for template_file in sorted(templates_dir.glob("*.md")):
        relative = ".sdlc/templates/%s" % template_file.name
        _copy_if_missing(template_file, root / relative, relative, dry_run, result)


def _copy_if_missing(
    src: Path, dst: Path, relative: str, dry_run: bool, result: InitResult
) -> None:
    if not src.is_file():
        return
    if dst.exists():
        result.skipped.append(relative)
        return
    if not dry_run:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(src), str(dst))
    result.copied.append(relative)

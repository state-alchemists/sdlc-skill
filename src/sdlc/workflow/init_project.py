"""Deterministic project scaffolding installation and stack discovery."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-001, CLI:REQ-010, CLI:NFR-001

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

from sdlc.config.loader import detect_project_stack, get_bundled_assets_root


@dataclass
class InitResult:
    copied: List[str] = field(default_factory=list)
    refreshed: List[str] = field(default_factory=list)
    skipped: List[str] = field(default_factory=list)
    stack: Dict[str, List[str]] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return {
            "copied": self.copied,
            "refreshed": self.refreshed,
            "skipped": self.skipped,
            "stack": self.stack,
            "errors": self.errors,
        }


def run_init_scaffolding(root: Path, dry_run: bool = False) -> InitResult:
    """Install or refresh `.sdlc/` scaffolding without overwriting project-owned files."""
    result = InitResult(stack=detect_project_stack(root))
    assets_root = get_bundled_assets_root()
    if not assets_root.is_dir():
        result.errors.append("Bundled assets directory not found at %s" % assets_root)
        return result
    _install_always_refresh(assets_root, root, dry_run, result)
    _install_never_overwrite(assets_root, root, dry_run, result)
    return result


def _install_always_refresh(
    assets_root: Path, root: Path, dry_run: bool, result: InitResult
) -> None:
    src = assets_root / "tools" / "sdlc-validate.py"
    dst = root / ".sdlc" / "tools" / "sdlc-validate.py"
    if not src.is_file():
        return
    existed = dst.exists()
    if not dry_run:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(src), str(dst))
    rel = ".sdlc/tools/sdlc-validate.py"
    (result.refreshed if existed else result.copied).append(rel)


def _install_never_overwrite(
    assets_root: Path, root: Path, dry_run: bool, result: InitResult
) -> None:
    single_files = (
        ("CONVENTIONS.md", ".sdlc/CONVENTIONS.md"),
        ("ANNOTATION.md", ".sdlc/ANNOTATION.md"),
        ("config.json", ".sdlc/config.json"),
    )
    for src_rel, dst_rel in single_files:
        _copy_if_missing(assets_root / src_rel, root / dst_rel, dst_rel, dry_run, result)
    templates_dir = assets_root / "templates"
    if templates_dir.is_dir():
        for template_file in sorted(templates_dir.glob("*.md")):
            dst_rel = ".sdlc/templates/%s" % template_file.name
            _copy_if_missing(template_file, root / dst_rel, dst_rel, dry_run, result)


def _copy_if_missing(
    src: Path, dst: Path, rel: str, dry_run: bool, result: InitResult
) -> None:
    if not src.is_file():
        return
    if dst.exists():
        result.skipped.append(rel)
        return
    if not dry_run:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(src), str(dst))
    result.copied.append(rel)

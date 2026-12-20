"""Project scaffolding: copy the package's asset bundle into `.sdlc/` once."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-001, CLI:REQ-010, CLI:NFR-001, INITB:REQ-001..004, INITB:NFR-001,
#   STATUS:REQ-010

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from sdlc.checks.finding import CheckReport
from sdlc.checks.ratchet import RATCHET_RELATIVE_PATH, write_ratchet_baseline
from sdlc.checks.runner import run_checks
from sdlc.checks.shape.files import collect_project_files
from sdlc.checks.traceability import run_traceability_check
from sdlc.config.loader import (
    detect_project_stack,
    get_bundled_assets_root,
    load_engine_config,
)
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
    baseline: Optional[Dict[str, int]] = None
    baseline_note: str = ""

    def to_dict(self) -> Dict[str, object]:
        return {
            "copied": self.copied,
            "skipped": self.skipped,
            "stack": self.stack,
            "errors": self.errors,
            "foreign": self.foreign,
            "baseline": self.baseline,
            "baseline_note": self.baseline_note,
            "next": ADOPT_STEP if self.foreign else None,
        }


def run_init_scaffolding(
    root: Path, dry_run: bool = False, record_baseline: bool = True
) -> InitResult:
    """Install missing `.sdlc/` files without overwriting any project-owned file."""
    result = InitResult(stack=detect_project_stack(root))
    config = load_config(str(root), Report())
    result.foreign = find_foreign_layouts(str(root), config)
    assets_root = get_bundled_assets_root()
    if not assets_root.is_dir():
        result.errors.append(
            "Asset bundle missing from the installed package at %s; "
            "reinstall with `pipx install zrb-sdlc-skill`." % assets_root
        )
        return result
    _copy_conventions(assets_root, root, dry_run, result)
    _copy_templates(assets_root, root, dry_run, result)
    if record_baseline and _is_baseline_due(root):
        _write_baseline(root, dry_run, result)
    return result


def _is_baseline_due(root: Path) -> bool:
    """A baseline is due once: the shape checks have files to measure, and no baseline."""
    if (root / RATCHET_RELATIVE_PATH).exists():
        return False
    engine_config, _ = load_engine_config(root)
    context = run_traceability_check(root, CheckReport(), raw_config=engine_config.raw)
    return bool(collect_project_files(root, context))


def _write_baseline(root: Path, dry_run: bool, result: InitResult) -> None:
    """Write what `sdlc ratchet update` writes, unless an error is still open."""
    if dry_run:
        result.copied.append(RATCHET_RELATIVE_PATH)
        return
    report = run_checks(root, apply_ratchet_baseline=False, with_map_checkers=False)
    open_errors = report.get_counts()["errors"]
    if open_errors:
        result.baseline_note = (
            "no baseline recorded: %d error(s) remain; fix them, then run "
            "`sdlc ratchet update`" % open_errors
        )
        return
    result.baseline = write_ratchet_baseline(root, report)
    result.copied.append(RATCHET_RELATIVE_PATH)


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

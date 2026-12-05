"""Config loading and deterministic project stack/linter discovery."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-001, CLI:REQ-002, CLI:NFR-001

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, List, Tuple

from sdlc.config.schema import EngineConfig, parse_engine_config

CONFIG_RELATIVE_PATH = ".sdlc/config.json"


def load_engine_config(root: Path) -> Tuple[EngineConfig, List[str]]:
    """Load `.sdlc/config.json` under `root`, falling back to defaults when absent."""
    config_path = root / CONFIG_RELATIVE_PATH
    if not config_path.is_file():
        return EngineConfig(), []
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return EngineConfig(), ["Cannot read %s: %s" % (CONFIG_RELATIVE_PATH, error)]
    if not isinstance(raw, dict):
        return EngineConfig(), ["%s must contain a JSON object." % CONFIG_RELATIVE_PATH]
    return parse_engine_config(raw)


def detect_project_stack(root: Path) -> Dict[str, List[str]]:
    """Inspect manifests in `root` to report languages and recommended linters."""
    languages: List[str] = []
    linters: List[str] = []
    if _has_any_file(root, ("pyproject.toml", "setup.py", "requirements.txt")):
        languages.append("python")
        linters.append("ruff (PLR0915, C901, N8xx, TID251) + import-linter")
    if _has_any_file(root, ("package.json", "tsconfig.json")):
        languages.append("javascript/typescript")
        linters.append(
            "eslint (@typescript-eslint/member-ordering, max-lines-per-function) + dependency-cruiser"
        )
    if (root / "go.mod").is_file():
        languages.append("go")
        linters.append("golangci-lint (funlen, depguard, revive)")
    if _has_any_file(root, ("pom.xml", "build.gradle", "build.gradle.kts")):
        languages.append("java")
        linters.append("checkstyle (DeclarationOrder / Sevntu) + ArchUnit")
    return {"languages": languages, "recommended_linters": linters}


def get_bundled_assets_root() -> Path:
    """Locate `skills/sdlc-init/assets` relative to this package when running from source."""
    package_root = Path(__file__).resolve().parents[3]
    candidate = package_root / "skills" / "sdlc-init" / "assets"
    if candidate.is_dir():
        return candidate
    env_override = os.environ.get("SDLC_ASSETS_DIR")
    if env_override:
        return Path(env_override)
    return candidate


def _has_any_file(root: Path, filenames: Tuple[str, ...]) -> bool:
    return any((root / name).is_file() for name in filenames)

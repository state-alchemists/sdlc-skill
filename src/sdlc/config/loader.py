"""Config loading, plus the stack and linter discovery surface other modules import."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-001, CLI:REQ-002, CLI:NFR-001

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import List, Tuple

from sdlc.config.schema import EngineConfig, parse_engine_config
from sdlc.config.tooling import detect_project_stack, get_tooling_recommendations

CONFIG_RELATIVE_PATH = ".sdlc/config.json"

__all__ = [
    "CONFIG_RELATIVE_PATH",
    "detect_project_stack",
    "get_bundled_assets_root",
    "get_tooling_recommendations",
    "load_engine_config",
]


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

"""Stack-aware `.sdlc/config.json` generator and legacy schema migrator."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-001, CLI:REQ-002, CLI:REQ-010

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Tuple

from sdlc.config.loader import CONFIG_RELATIVE_PATH
from sdlc.config.presets import VALID_PRESETS, build_preset_opinions
from sdlc.config.schema import is_legacy_config_dict, migrate_legacy_config_dict
from sdlc.config.tooling import get_tooling_recommendations


def build_project_config(root: Path, preset: str = "standard") -> Dict[str, Any]:
    """Build a stack-aware `.sdlc/config.json` dict for `root` using `preset`."""
    if preset not in VALID_PRESETS:
        raise ValueError(
            "Unknown preset '%s'; expected %s." % (preset, ", ".join(VALID_PRESETS))
        )
    root = Path(root)
    languages = detect_canonical_languages(root)
    commands = discover_project_commands(root, languages)
    return {
        "languages": languages or ["auto"],
        "commands": commands,
        "opinions": build_preset_opinions(preset),
        "ratchet": {"tight": preset == "strict"},
        "gates": {
            "semgrep": {"enabled": "auto"},
            "lizard": {"enabled": False},
            "checkers": [],
        },
        "allow": {},
    }


def write_project_config(
    root: Path,
    preset: str = "standard",
    force: bool = False,
    dry_run: bool = False,
) -> Tuple[bool, str, Dict[str, Any]]:
    """Write `.sdlc/config.json` safely without overwriting unless `force` is set."""
    root = Path(root)
    config_path = root / CONFIG_RELATIVE_PATH
    payload = build_project_config(root, preset=preset)
    if config_path.exists() and not force:
        return (
            False,
            "%s already exists; pass --force to overwrite or `sdlc config migrate`."
            % CONFIG_RELATIVE_PATH,
            payload,
        )
    if not dry_run:
        _write_json_atomic(config_path, payload)
    verb = "Would write" if dry_run else "Wrote"
    return True, "%s %s (preset=%s)." % (verb, CONFIG_RELATIVE_PATH, preset), payload


def migrate_project_config(
    root: Path, dry_run: bool = False
) -> Tuple[bool, str, Dict[str, Any]]:
    """Migrate a legacy `.sdlc/config.json` (`shape`/`naming`) to `opinions`."""
    config_path = Path(root) / CONFIG_RELATIVE_PATH
    if not config_path.is_file():
        return False, "No %s found; run `sdlc config init`." % CONFIG_RELATIVE_PATH, {}
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return False, "Cannot read %s: %s" % (CONFIG_RELATIVE_PATH, error), {}
    if not isinstance(raw, dict):
        return False, "%s must contain a JSON object." % CONFIG_RELATIVE_PATH, {}
    if not is_legacy_config_dict(raw):
        return True, "%s already uses the opinions schema." % CONFIG_RELATIVE_PATH, raw
    migrated = migrate_legacy_config_dict(raw)
    if not dry_run:
        _write_json_atomic(config_path, migrated)
    verb = "Would migrate" if dry_run else "Migrated"
    return (
        True,
        "%s %s to the opinions schema." % (verb, CONFIG_RELATIVE_PATH),
        migrated,
    )


def detect_canonical_languages(root: Path) -> List[str]:
    """Map detected stack manifests to canonical language identifiers."""
    found: List[str] = []
    for item in get_tooling_recommendations(root):
        lang = item["language"]
        if lang == "javascript/typescript":
            canonical = (
                "typescript" if (root / "tsconfig.json").is_file() else "javascript"
            )
        elif lang == "c#":
            canonical = "csharp"
        else:
            canonical = lang
        if canonical not in found:
            found.append(canonical)
    return found


def discover_project_commands(root: Path, languages: List[str]) -> Dict[str, str]:
    """Infer existing test, lint, typecheck, and format-check commands from manifests."""
    commands = {
        "test": "",
        "lint": "",
        "typecheck": "",
        "format_check": "",
        "runtime_verify": "",
    }
    _discover_script_commands(root, commands)
    if "python" in languages:
        _discover_python_commands(root, commands)
    if "typescript" in languages or "javascript" in languages:
        _discover_js_commands(root, commands)
    if "go" in languages:
        _discover_go_commands(commands)
    if "rust" in languages:
        _discover_rust_commands(commands)
    if "java" in languages or "kotlin" in languages:
        _discover_jvm_commands(root, commands)
    if "csharp" in languages:
        _discover_dotnet_commands(commands)
    return commands


def _discover_script_commands(root: Path, commands: Dict[str, str]) -> None:
    for script in ("bin/test.sh", "zrb-test.sh"):
        if (root / script).is_file():
            commands["test"] = script
            return


def _discover_python_commands(root: Path, commands: Dict[str, str]) -> None:
    pyproject = _read_text(root / "pyproject.toml")
    prefix = _get_python_runner_prefix(pyproject)
    if not commands["test"]:
        if "pytest" in pyproject or (root / "pytest.ini").is_file():
            commands["test"] = "%spytest -x --tb=short" % prefix
    if not commands["lint"]:
        if "ruff" in pyproject or (root / "ruff.toml").is_file():
            commands["lint"] = "%sruff check ." % prefix
        elif "flake8" in pyproject or (root / ".flake8").is_file():
            commands["lint"] = "%sflake8 ." % prefix
    if not commands["typecheck"]:
        if "pyright" in pyproject or (root / "pyrightconfig.json").is_file():
            commands["typecheck"] = "%spyright" % prefix
        elif "mypy" in pyproject or (root / "mypy.ini").is_file():
            commands["typecheck"] = "%smypy ." % prefix
    if not commands["format_check"]:
        if "ruff" in pyproject:
            commands["format_check"] = "%sruff format --check ." % prefix
        elif "black" in pyproject:
            commands["format_check"] = "%sblack --check ." % prefix


def _discover_js_commands(root: Path, commands: Dict[str, str]) -> None:
    pkg_text = _read_text(root / "package.json")
    if not pkg_text:
        return
    try:
        pkg = json.loads(pkg_text)
    except ValueError:
        return
    scripts = pkg.get("scripts") if isinstance(pkg, dict) else None
    if not isinstance(scripts, dict):
        return
    pm = _get_node_package_manager(root)
    if not commands["test"] and "test" in scripts:
        commands["test"] = "%s test" % pm
    if not commands["lint"] and "lint" in scripts:
        commands["lint"] = "%s run lint" % pm
    if not commands["typecheck"]:
        if "typecheck" in scripts:
            commands["typecheck"] = "%s run typecheck" % pm
        elif (root / "tsconfig.json").is_file():
            commands["typecheck"] = "npx tsc --noEmit"


def _discover_go_commands(commands: Dict[str, str]) -> None:
    commands["test"] = commands["test"] or "go test -race ./..."
    commands["lint"] = commands["lint"] or "go vet ./..."


def _discover_rust_commands(commands: Dict[str, str]) -> None:
    commands["test"] = commands["test"] or "cargo test"
    commands["lint"] = commands["lint"] or "cargo clippy --all-targets -- -D warnings"
    commands["format_check"] = commands["format_check"] or "cargo fmt --check"


def _discover_jvm_commands(root: Path, commands: Dict[str, str]) -> None:
    if (root / "gradlew").is_file():
        commands["test"] = commands["test"] or "./gradlew test"
    elif (root / "pom.xml").is_file():
        commands["test"] = commands["test"] or "mvn test"


def _discover_dotnet_commands(commands: Dict[str, str]) -> None:
    commands["test"] = commands["test"] or "dotnet test"


def _get_python_runner_prefix(pyproject_text: str) -> str:
    if "[tool.poetry]" in pyproject_text:
        return "poetry run "
    if "[tool.uv]" in pyproject_text:
        return "uv run "
    return ""


def _get_node_package_manager(root: Path) -> str:
    if (root / "pnpm-lock.yaml").is_file():
        return "pnpm"
    if (root / "yarn.lock").is_file():
        return "yarn"
    if (root / "bun.lockb").is_file() or (root / "bun.lock").is_file():
        return "bun"
    return "npm"


def _read_text(path: Path) -> str:
    if not path.is_file():
        return ""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _write_json_atomic(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.replace(str(tmp), str(path))

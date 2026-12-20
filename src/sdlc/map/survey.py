"""Deterministic read-only repository survey for `/sdlc-map` audience discovery."""

# SPEC: .sdlc/specs/map/spec.md
# IMPLEMENTS: MAP:REQ-001, MAP:REQ-002

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List

from sdlc.config.bootstrap import detect_canonical_languages, discover_project_commands
from sdlc.config.tooling import SKIP_DIRECTORIES
from sdlc.scan_scope import is_nested_checkout, remove_nested_checkouts

ENTRY_FILENAMES = frozenset(
    {
        "__main__.py",
        "main.py",
        "cli.py",
        "app.py",
        "server.py",
        "main.go",
        "main.rs",
        "lib.rs",
        "index.ts",
        "index.js",
        "main.ts",
        "main.js",
        "app.ts",
        "app.tsx",
        "Program.cs",
        "Main.java",
        "Application.java",
        "manage.py",
        "wsgi.py",
        "asgi.py",
    }
)
DOC_CANDIDATES = (
    "README.md",
    "AGENTS.md",
    "CLAUDE.md",
    "CONTRIBUTING.md",
    "ARCHITECTURE.md",
    "docs/architecture.md",
    "docs/ARCHITECTURE.md",
    "docs/architecture/README.md",
    ".sdlc/docs/architecture.md",
    ".sdlc/map/MAP.md",
)
CI_CANDIDATES = (
    ".github/workflows",
    ".gitlab-ci.yml",
    "Makefile",
    "Jenkinsfile",
    ".pre-commit-config.yaml",
    "bin/test.sh",
    "zrb-test.sh",
)


def collect_repository_survey(root: Path) -> Dict[str, Any]:
    """Return a structured read-only survey of `root` for `/sdlc-map`."""
    root = Path(root)
    languages = detect_canonical_languages(root)
    return {
        "root": root.name,
        "languages": languages,
        "commands": discover_project_commands(root, languages),
        "top_tree": _collect_top_tree(root),
        "entry_points": _find_entry_points(root),
        "docs": [path for path in DOC_CANDIDATES if (root / path).exists()],
        "enforcement": [path for path in CI_CANDIDATES if (root / path).exists()],
        "has_sdlc_config": (root / ".sdlc" / "config.json").is_file(),
        "has_sdlc_map": (root / ".sdlc" / "map" / "map.json").is_file(),
    }


def format_survey_text(survey: Dict[str, Any]) -> str:
    """Format a repository survey as compact human-readable text."""
    lines = [
        "Repository: %s" % survey["root"],
        "Languages: %s" % (", ".join(survey["languages"]) or "none detected"),
        "Config: %s | Map: %s"
        % (
            "present" if survey["has_sdlc_config"] else "absent",
            "installed" if survey["has_sdlc_map"] else "absent",
        ),
        "Entry points (%d): %s"
        % (
            len(survey["entry_points"]),
            ", ".join(survey["entry_points"][:15]) or "none",
        ),
        "Docs: %s" % (", ".join(survey["docs"]) or "none"),
        "Enforcement: %s" % (", ".join(survey["enforcement"]) or "none"),
        "Top tree:",
    ]
    for entry in survey["top_tree"][:40]:
        lines.append("  %s" % entry)
    return "\n".join(lines)


def _collect_top_tree(root: Path) -> List[str]:
    entries: List[str] = []
    for child in sorted(root.iterdir(), key=lambda p: (not p.is_dir(), p.name)):
        if child.name in SKIP_DIRECTORIES or child.name.startswith("."):
            continue
        if child.is_dir() and is_nested_checkout(str(child)):
            continue
        if child.is_dir():
            entries.append("%s/" % child.name)
            for grand in sorted(
                child.iterdir(), key=lambda p: (not p.is_dir(), p.name)
            ):
                if grand.name in SKIP_DIRECTORIES or grand.name.startswith("."):
                    continue
                if grand.is_dir() and is_nested_checkout(str(grand)):
                    continue
                suffix = "/" if grand.is_dir() else ""
                entries.append("%s/%s%s" % (child.name, grand.name, suffix))
        else:
            entries.append(child.name)
    return entries


def _find_entry_points(root: Path) -> List[str]:
    found: List[str] = []
    for current, dirnames, filenames in os.walk(str(root)):
        dirnames[:] = remove_nested_checkouts(
            current,
            sorted(
                d
                for d in dirnames
                if d not in SKIP_DIRECTORIES and not d.startswith(".")
            ),
        )
        for filename in sorted(filenames):
            if filename in ENTRY_FILENAMES:
                rel = os.path.relpath(os.path.join(current, filename), str(root))
                found.append(rel.replace("\\", "/"))
    return found[:30]

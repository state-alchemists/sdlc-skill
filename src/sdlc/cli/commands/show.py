"""`sdlc show`: print a shipped asset before the project has a copy."""

# SPEC: .sdlc/specs/assets/spec.md
# IMPLEMENTS: ASSET:REQ-001, ASSET:REQ-002, ASSET:REQ-003

from __future__ import annotations

import argparse
import sys
from pathlib import Path, PurePosixPath
from typing import Optional

from sdlc.checks.finding import EXIT_CLEAN, EXIT_ERRORS
from sdlc.cli.formatters import format_json_payload
from sdlc.config.loader import get_bundled_assets_root


def add_show_parser(sub: argparse._SubParsersAction) -> None:
    """Register `sdlc show <path>`."""
    p = sub.add_parser("show", help="Print a shipped asset before it is installed.")
    p.add_argument("asset", help="Path inside the asset bundle, e.g. CONVENTIONS.md.")
    p.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    p.set_defaults(handler=handle_show)


def handle_show(args: argparse.Namespace) -> int:
    """Print the requested asset, or explain why it cannot be shown."""
    asset_path = get_asset_path(args.asset)
    if asset_path is None:
        message = "No shipped asset at '%s'." % args.asset
        if args.as_json:
            print(format_json_payload({"ok": False, "message": message}))
        else:
            print(message, file=sys.stderr)
        return EXIT_ERRORS
    content = asset_path.read_text(encoding="utf-8")
    if args.as_json:
        print(format_json_payload({"ok": True, "path": args.asset, "content": content}))
    else:
        print(content, end="" if content.endswith("\n") else "\n")
    return EXIT_CLEAN


def get_asset_path(asset: str) -> Optional[Path]:
    """Resolve `asset` inside the bundle, or None when absent or unsafe."""
    relative = PurePosixPath(asset)
    if relative.is_absolute() or ".." in relative.parts or not relative.parts:
        return None
    root = get_bundled_assets_root().resolve()
    candidate = (root / Path(*relative.parts)).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    return candidate if candidate.is_file() else None

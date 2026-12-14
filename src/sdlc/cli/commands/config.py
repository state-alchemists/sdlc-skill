"""`sdlc config init|migrate|show`: bootstrap and maintain `.sdlc/config.json`."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-001, CLI:REQ-002, CLI:REQ-010

from __future__ import annotations

import argparse
import dataclasses
import sys
from pathlib import Path

from sdlc.checks.finding import EXIT_CLEAN, EXIT_ERRORS
from sdlc.cli.formatters import format_json_payload
from sdlc.config.bootstrap import (
    VALID_PRESETS,
    migrate_project_config,
    write_project_config,
)
from sdlc.config.loader import load_engine_config


def add_config_parser(sub: argparse._SubParsersAction) -> None:
    """Register `sdlc config init`, `sdlc config migrate`, and `sdlc config show`."""
    p = sub.add_parser("config", help="Create, migrate, or inspect .sdlc/config.json.")
    cfg_sub = p.add_subparsers(dest="config_command")

    init = cfg_sub.add_parser(
        "init", help="Generate a stack-aware .sdlc/config.json without extra artifacts."
    )
    init.add_argument("--root", default=".", help="Project root directory.")
    init.add_argument(
        "--preset",
        choices=VALID_PRESETS,
        default="standard",
        help="Opinion preset: minimal, standard (default), or strict.",
    )
    init.add_argument(
        "--force", action="store_true", help="Overwrite existing .sdlc/config.json."
    )
    init.add_argument("--dry-run", action="store_true", help="Preview without writing.")
    init.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    init.set_defaults(handler=handle_config_init)

    migrate = cfg_sub.add_parser(
        "migrate", help="Migrate legacy shape/naming config to the opinions schema."
    )
    migrate.add_argument("--root", default=".", help="Project root directory.")
    migrate.add_argument(
        "--dry-run", action="store_true", help="Preview without writing."
    )
    migrate.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    migrate.set_defaults(handler=handle_config_migrate)

    show = cfg_sub.add_parser(
        "show", help="Print the resolved configuration for a project."
    )
    show.add_argument("--root", default=".", help="Project root directory.")
    show.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    show.set_defaults(handler=handle_config_show)


def handle_config_init(args: argparse.Namespace) -> int:
    """Create a stack-aware `.sdlc/config.json`."""
    ok, message, payload = write_project_config(
        Path(args.root).resolve(),
        preset=args.preset,
        force=args.force,
        dry_run=args.dry_run,
    )
    if args.as_json:
        print(format_json_payload({"ok": ok, "message": message, "config": payload}))
    else:
        stream = sys.stdout if ok else sys.stderr
        print(message, file=stream)
    return EXIT_CLEAN if ok else EXIT_ERRORS


def handle_config_migrate(args: argparse.Namespace) -> int:
    """Migrate a legacy `.sdlc/config.json` to the `opinions` schema."""
    ok, message, payload = migrate_project_config(
        Path(args.root).resolve(), dry_run=args.dry_run
    )
    if args.as_json:
        print(format_json_payload({"ok": ok, "message": message, "config": payload}))
    else:
        stream = sys.stdout if ok else sys.stderr
        print(message, file=stream)
    return EXIT_CLEAN if ok else EXIT_ERRORS


def handle_config_show(args: argparse.Namespace) -> int:
    """Print the resolved `EngineConfig` and any validation errors."""
    config, errors = load_engine_config(Path(args.root).resolve())
    payload = {
        "languages": list(config.languages),
        "docs_root": config.docs_root,
        "commands": dataclasses.asdict(config.commands),
        "opinions": dataclasses.asdict(config.opinions),
        "ratchet": dataclasses.asdict(config.ratchet),
        "gates": dataclasses.asdict(config.gates),
        "is_legacy_schema": config.is_legacy_schema,
        "errors": errors,
    }
    print(format_json_payload(payload))
    return EXIT_ERRORS if errors else EXIT_CLEAN

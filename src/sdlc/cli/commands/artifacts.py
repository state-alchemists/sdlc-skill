"""`sdlc init`, `sdlc key`, and `sdlc promote`: scaffold and maintain spec artifacts."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-007

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sdlc.artifacts.keys import claim_feature_key
from sdlc.artifacts.promote import promote_quickfix_delta
from sdlc.checks.finding import EXIT_CLEAN, EXIT_ERRORS
from sdlc.cli.formatters import format_json_payload
from sdlc.config.bootstrap import VALID_PRESETS, write_project_config
from sdlc.config.tooling import get_tooling_recommendations
from sdlc.workflow.init_project import ADOPT_STEP, run_init_scaffolding


def add_init_parser(sub: argparse._SubParsersAction) -> None:
    """Register `sdlc init`."""
    p = sub.add_parser("init", help="Install missing .sdlc/ scaffolding safely.")
    p.add_argument("--root", default=".", help="Project root directory.")
    p.add_argument("--dry-run", action="store_true", help="Preview without writing.")
    p.add_argument(
        "--config-only",
        action="store_true",
        help="Write only a stack-aware .sdlc/config.json without templates or docs.",
    )
    p.add_argument(
        "--preset",
        choices=VALID_PRESETS,
        default="standard",
        help="Opinion preset used with --config-only (minimal, standard, strict).",
    )
    p.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    p.set_defaults(handler=handle_init)


def handle_init(args: argparse.Namespace) -> int:
    """Scaffold missing artifacts and report the detected stack and linter advice."""
    root = Path(args.root).resolve()
    if args.config_only:
        ok, message, payload = write_project_config(
            root, preset=args.preset, dry_run=args.dry_run
        )
        if args.as_json:
            print(
                format_json_payload({"ok": ok, "message": message, "config": payload})
            )
        else:
            print(message, file=sys.stdout if ok else sys.stderr)
        return EXIT_CLEAN if ok else EXIT_ERRORS
    result = run_init_scaffolding(root, dry_run=args.dry_run)
    if args.as_json:
        print(format_json_payload(result.to_dict()))
    else:
        print("copied=%d skipped=%d" % (len(result.copied), len(result.skipped)))
        if result.stack.get("languages"):
            print("detected stack: %s" % ", ".join(result.stack["languages"]))
        for item in get_tooling_recommendations(root):
            print(
                "lint for %s: %s — %s"
                % (item["language"], item["linter"], item["install"])
            )
        for item in result.foreign:
            print("found %s layout at %s" % (item["kind"], item["path"]))
        if result.foreign:
            print("wrote scaffolding only; next: %s" % ADOPT_STEP)
        for error in result.errors:
            print("ERROR: %s" % error, file=sys.stderr)
    return EXIT_ERRORS if result.errors else EXIT_CLEAN


def add_key_parser(sub: argparse._SubParsersAction) -> None:
    """Register `sdlc key claim`."""
    p = sub.add_parser("key", help="Manage Feature Key claims.")
    key_sub = p.add_subparsers(dest="key_command")
    claim = key_sub.add_parser("claim", help="Atomically claim a Feature Key.")
    claim.add_argument("feature_key", help="Uppercase Feature Key (e.g. AUTH).")
    claim.add_argument("slug", help="Feature slug or name.")
    claim.add_argument("--root", default=".", help="Project root directory.")
    claim.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    claim.set_defaults(handler=handle_key_claim)


def handle_key_claim(args: argparse.Namespace) -> int:
    """Claim the Feature Key for the slug and report the outcome."""
    ok, message = claim_feature_key(
        Path(args.root).resolve(), args.feature_key, args.slug
    )
    if args.as_json:
        print(format_json_payload({"ok": ok, "message": message}))
    else:
        print(message)
    return EXIT_CLEAN if ok else EXIT_ERRORS


def add_promote_parser(sub: argparse._SubParsersAction) -> None:
    """Register `sdlc promote`."""
    p = sub.add_parser("promote", help="Promote a quickfix delta into spec.md.")
    p.add_argument("delta", help="Path to quickfix-<ts>.md delta file.")
    p.add_argument(
        "--no-archive", action="store_true", help="Leave delta file in place."
    )
    p.add_argument(
        "--yes", action="store_true", help="Confirm mutation non-interactively."
    )
    p.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    p.set_defaults(handler=handle_promote)


def handle_promote(args: argparse.Namespace) -> int:
    """Require explicit confirmation, then promote the delta and archive it."""
    if not args.yes:
        message = "Refusing to edit spec.md without --yes confirmation."
        if args.as_json:
            print(format_json_payload({"ok": False, "message": message}))
        else:
            print(message, file=sys.stderr)
        return EXIT_ERRORS
    ok, message = promote_quickfix_delta(
        Path(args.delta).resolve(), archive=not args.no_archive
    )
    if args.as_json:
        print(format_json_payload({"ok": ok, "message": message}))
    else:
        print(message)
    return EXIT_CLEAN if ok else EXIT_ERRORS

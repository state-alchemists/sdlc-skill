"""`sdlc init`, `key`, `spec` and `promote`: scaffold and maintain spec artifacts."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: ALIAS:REQ-003, CLI:REQ-007, INITB:REQ-003, INITB:REQ-005, SPECV:REQ-007,
#   SPECV:REQ-010

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any, Dict, Tuple

from sdlc.artifacts.init_baseline import build_dry_run_lines
from sdlc.artifacts.keys import claim_feature_key, create_feature_slug
from sdlc.artifacts.promote import promote_quickfix_delta
from sdlc.artifacts.spec_verbs import approve_spec, create_delta, create_spec
from sdlc.checks.finding import ERROR, EXIT_CLEAN, EXIT_ERRORS, CheckReport
from sdlc.checks.traceability import run_traceability_check
from sdlc.cli.formatters import format_json_payload
from sdlc.config.bootstrap import VALID_PRESETS, write_project_config
from sdlc.config.loader import load_engine_config
from sdlc.config.tooling import get_tooling_recommendations
from sdlc.status.feature import get_feature_status
from sdlc.traceability.spec_key import get_spec_paths_by_slug
from sdlc.workflow.tag_file import write_file_header
from sdlc.workflow.init_project import ADOPT_STEP, run_init_scaffolding

# Findings that approving a spec must not wait on: code and tests come after it.
TRACE_CHECKS = ("trace-code", "trace-test")


def add_init_parser(sub: argparse._SubParsersAction) -> None:
    """Register `sdlc init`."""
    p = sub.add_parser("init", help="Install missing .sdlc/ scaffolding safely.")
    p.add_argument("--root", default=".", help="Project root directory.")
    p.add_argument("--dry-run", action="store_true", help="Preview without writing.")
    p.add_argument(
        "--no-baseline",
        action="store_true",
        help="Do not record the shape baseline in .sdlc/ratchet.json.",
    )
    p.add_argument(
        "--minimal",
        "--config-only",
        action="store_true",
        dest="config_only",
        help="Write only a stack-aware .sdlc/config.json, without templates or docs "
        "(--config-only is the older name).",
    )
    p.add_argument(
        "--preset",
        choices=VALID_PRESETS,
        default="standard",
        help="Opinion preset used with --minimal (minimal, standard, strict).",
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
    result = run_init_scaffolding(
        root, dry_run=args.dry_run, record_baseline=not args.no_baseline
    )
    if args.as_json:
        print(format_json_payload(result.to_dict()))
    else:
        _write_init_outcome(root, result, args.dry_run)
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


def add_spec_parser(sub: argparse._SubParsersAction) -> None:
    """Register `sdlc spec new | delta | approve`."""
    p = sub.add_parser("spec", help="Write a new spec, a quickfix delta, or approve.")
    verbs = p.add_subparsers(dest="spec_command", required=True)
    for verb, handler, help_text in (
        ("new", handle_spec_new, "Claim a key and write a draft spec."),
        ("delta", handle_spec_delta, "Write a quickfix delta beside the spec."),
        ("approve", handle_spec_approve, "Set the status line to approved today."),
    ):
        command = verbs.add_parser(verb, help=help_text)
        command.add_argument("slug", help="Feature slug or name.")
        command.add_argument("--root", default=".", help="Project root directory.")
        command.add_argument(
            "--json", action="store_true", dest="as_json", help="Emit JSON output."
        )
        if verb != "approve":
            command.add_argument(
                "--dry-run", action="store_true", help="Preview without writing."
            )
        if verb == "new":
            command.add_argument("--key", required=True, help="Feature Key to claim.")
            command.add_argument("--name", default=None, help="Title of the spec.")
        command.set_defaults(handler=handler)


def handle_spec_new(args: argparse.Namespace) -> int:
    """Claim the key and write a draft spec for a slug that has none."""
    root = Path(args.root).resolve()
    exists = create_feature_slug(args.slug) in get_spec_paths_by_slug(str(root))
    outcome = create_spec(root, args.slug, args.key, args.name, args.dry_run, exists)
    return _print_outcome(outcome, args.as_json)


def handle_spec_delta(args: argparse.Namespace) -> int:
    """Write a quickfix delta beside an existing spec and name the next REQ ID."""
    root = Path(args.root).resolve()
    slug = create_feature_slug(args.slug)
    spec_path, specs = _find_spec(root, slug)
    status = get_feature_status(root, slug, specs) if spec_path else {}
    outcome = create_delta(
        root,
        spec_path,
        slug,
        status.get("key") or "",
        status.get("next_req") or "",
        args.dry_run,
    )
    return _print_outcome(outcome, args.as_json)


def handle_spec_approve(args: argparse.Namespace) -> int:
    """Approve a spec unless a placeholder or a non-trace ERROR is still in it."""
    root = Path(args.root).resolve()
    slug = create_feature_slug(args.slug)
    spec_path, specs = _find_spec(root, slug)
    if spec_path is None:
        message = "No spec for '%s'; use `sdlc spec new %s`." % (slug, slug)
        return _print_outcome((False, message, {}), args.as_json)
    relative = os.path.relpath(str(spec_path), str(root)).replace(os.sep, "/")
    key = (specs.get(slug) or {}).get("feature_key")
    identity = {"path": relative, "slug": slug, "key": key}
    report = CheckReport()
    run_traceability_check(root, report, slug, load_engine_config(root)[0].raw)
    problems = [
        "%s: %s (%s)" % (item.check, item.message, item.location)
        for item in report.findings
        if item.severity == ERROR
        and item.location.startswith(relative)
        and item.check not in TRACE_CHECKS
    ]
    return _print_outcome(approve_spec(spec_path, problems, identity), args.as_json)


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


def add_tag_parser(sub: argparse._SubParsersAction) -> None:
    """Register `sdlc tag <file> <ID>...`."""
    p = sub.add_parser(
        "tag", help="Write or merge a file's IMPLEMENTS:/COVERS: header."
    )
    p.add_argument("file", help="Source or test file to tag.")
    p.add_argument("ids", nargs="+", help="IDs or ranges: KEY:REQ-001 KEY:UT-001..004.")
    p.add_argument("--role", choices=("implements", "covers"), default=None)
    p.add_argument("--root", default=".", help="Project root directory.")
    p.add_argument("--dry-run", action="store_true", help="Preview without writing.")
    p.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    p.set_defaults(handler=handle_tag)


def handle_tag(args: argparse.Namespace) -> int:
    """Write or merge the header, or refuse with exit 2 and write nothing."""
    root = Path(args.root).resolve()
    outcome = write_file_header(root, args.file, args.ids, args.role, args.dry_run)
    return _print_outcome(outcome, args.as_json)


def _find_spec(root: Path, slug: str) -> Tuple[Any, Dict[str, Dict[str, Any]]]:
    """Return the spec's path (or None) and every parsed spec, by slug."""
    path = get_spec_paths_by_slug(str(root)).get(slug)
    if path is None:
        return None, {}
    context = run_traceability_check(
        root, CheckReport(), None, load_engine_config(root)[0].raw
    )
    return Path(path), context.specs_by_slug


def _print_outcome(outcome: Tuple[bool, str, Dict[str, Any]], as_json: bool) -> int:
    ok, message, payload = outcome
    if as_json:
        print(format_json_payload(dict(payload, ok=ok, message=message)))
    else:
        print(message, file=sys.stdout if ok else sys.stderr)
    return EXIT_CLEAN if ok else EXIT_ERRORS


def _write_init_outcome(root: Path, result, dry_run: bool) -> None:
    """Print what `init` wrote, or with `--dry-run` what it would create."""
    if dry_run:
        print("\n".join(build_dry_run_lines(result.copied)))
    else:
        print("copied=%d skipped=%d" % (len(result.copied), len(result.skipped)))
    if result.baseline is not None:
        print(
            "recorded the shape baseline in .sdlc/ratchet.json, as `sdlc ratchet "
            "update` does: %s" % (result.baseline or "clean (0 baselines)")
        )
    if result.baseline_note:
        print(result.baseline_note)
    if result.stack.get("languages"):
        print("detected stack: %s" % ", ".join(result.stack["languages"]))
    for item in get_tooling_recommendations(root):
        print(
            "lint for %s: %s — %s" % (item["language"], item["linter"], item["install"])
        )
    for item in result.foreign:
        print("found %s layout at %s" % (item["kind"], item["path"]))
    if result.foreign:
        print("wrote scaffolding only; next: %s" % ADOPT_STEP)
    for error in result.errors:
        print("ERROR: %s" % error, file=sys.stderr)

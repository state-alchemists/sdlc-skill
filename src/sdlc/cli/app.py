"""Top-level `sdlc` CLI argument parser and command dispatcher."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-001, CLI:REQ-006, CLI:REQ-007, CLI:REQ-008, CLI:REQ-009, CLI:REQ-010, CLI:NFR-001

from __future__ import annotations

import argparse
import importlib.metadata
import sys
from pathlib import Path
from typing import List, Optional

import sdlc.traceability as traceability_engine
from sdlc.artifacts.keys import claim_feature_key
from sdlc.artifacts.promote import promote_quickfix_delta
from sdlc.checks.finding import EXIT_CLEAN, EXIT_ERRORS
from sdlc.checks.ratchet import write_ratchet_baseline
from sdlc.checks.runner import run_checks
from sdlc.cli.formatters import format_check_report_text, format_json_payload
from sdlc.cli.install_commands import add_install_parser
from sdlc.cli.map_commands import add_map_parser
from sdlc.cli.show_commands import add_show_parser
from sdlc.cli.weed_commands import add_weed_parser
from sdlc.config.tooling import get_tooling_recommendations
from sdlc.garden.weeds import report_garden_debt
from sdlc.workflow.implement import run_implement_workflow
from sdlc.workflow.init_project import run_init_scaffolding
from sdlc.workflow.review import run_review_workflow


def main(argv: Optional[List[str]] = None) -> int:
    """Parse CLI arguments, execute the selected subcommand, and return its exit code."""
    parser = create_argument_parser()
    args = parser.parse_args(argv)
    handler = getattr(args, "handler", None)
    if handler is None:
        parser.print_help()
        return EXIT_CLEAN
    return int(handler(args))


def create_argument_parser() -> argparse.ArgumentParser:
    """Construct the `sdlc` CLI argument parser with all deterministic subcommands."""
    parser = argparse.ArgumentParser(
        prog="sdlc",
        description="Deterministic SDLC engine for humans, AI coding agents, and CI.",
    )
    parser.add_argument("--version", action="version", version=_get_cli_version())
    sub = parser.add_subparsers(dest="command")
    _add_check_parser(sub)
    _add_validate_parser(sub)
    _add_init_parser(sub)
    _add_key_parser(sub)
    _add_promote_parser(sub)
    _add_ratchet_parser(sub)
    _add_implement_parser(sub)
    _add_review_parser(sub)
    add_weed_parser(sub)
    add_map_parser(sub)
    add_show_parser(sub)
    add_install_parser(sub)
    return parser


def _add_check_parser(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser("check", help="Run all deterministic SDLC and shape gates.")
    p.add_argument("--root", default=".", help="Project root directory.")
    p.add_argument("--feature", default=None, help="Restrict findings to one feature slug.")
    p.add_argument("--strict", action="store_true", help="Exit 1 on warnings.")
    p.add_argument("--with-tests", action="store_true", help="Run configured test/lint gates.")
    p.add_argument("--no-map", action="store_true", help="Skip the .sdlc/map checkers.")
    p.add_argument("--no-external", action="store_true", help="Skip semgrep and lizard gates.")
    p.add_argument("--verbose", action="store_true", help="Print every INFO finding, not a summary.")
    p.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")
    p.set_defaults(handler=_handle_check)


def _add_validate_parser(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser("validate", help="Run traceability, EARS, and ID-hygiene checks only.")
    p.add_argument("--root", default=".", help="Project root directory.")
    p.add_argument("--feature", default=None, help="Restrict findings to one feature slug.")
    p.add_argument("--strict", action="store_true", help="Exit 1 on warnings.")
    p.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="GLOB",
        help="Skip files matching this glob when scanning for tags (repeatable).",
    )
    p.add_argument(
        "--relax-tag-roles",
        action="store_true",
        help="Migration ramp: count tags from any file and warn on misplacement.",
    )
    p.add_argument("--verbose", action="store_true", help="Print every INFO finding, not a summary.")
    p.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")
    p.set_defaults(handler=_handle_validate)


def _add_init_parser(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser("init", help="Install missing .sdlc/ scaffolding safely.")
    p.add_argument("--root", default=".", help="Project root directory.")
    p.add_argument("--dry-run", action="store_true", help="Preview without writing.")
    p.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")
    p.set_defaults(handler=_handle_init)


def _add_key_parser(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser("key", help="Manage Feature Key claims.")
    key_sub = p.add_subparsers(dest="key_command")
    claim = key_sub.add_parser("claim", help="Atomically claim a Feature Key.")
    claim.add_argument("feature_key", help="Uppercase Feature Key (e.g. AUTH).")
    claim.add_argument("slug", help="Feature slug or name.")
    claim.add_argument("--root", default=".", help="Project root directory.")
    claim.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")
    claim.set_defaults(handler=_handle_key_claim)


def _add_promote_parser(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser("promote", help="Promote a quickfix delta into spec.md.")
    p.add_argument("delta", help="Path to quickfix-<ts>.md delta file.")
    p.add_argument("--no-archive", action="store_true", help="Leave delta file in place.")
    p.add_argument("--yes", action="store_true", help="Confirm mutation non-interactively.")
    p.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")
    p.set_defaults(handler=_handle_promote)


def _add_ratchet_parser(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser("ratchet", help="Manage .sdlc/ratchet.json shape baselines.")
    r_sub = p.add_subparsers(dest="ratchet_command")
    upd = r_sub.add_parser("update", help="Record current shape warning counts as baseline.")
    upd.add_argument("--root", default=".", help="Project root directory.")
    upd.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")
    upd.set_defaults(handler=_handle_ratchet_update)


def _add_implement_parser(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser("implement", help="Run bounded implementation loop with .sdlc/ guard.")
    p.add_argument("slug", help="Feature slug.")
    p.add_argument("--root", default=".", help="Project root directory.")
    p.add_argument("--runner", default=None, help="Runner: auto, zrb, claude, codex, agy.")
    p.add_argument("--plan-only", action="store_true", help="Print assembled prompt only.")
    p.add_argument("--allow-nested", action="store_true", help="Allow nested agent spawn.")
    p.add_argument("--no-tests", action="store_true", help="Skip configured shell test gates.")
    p.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")
    p.set_defaults(handler=_handle_implement)


def _add_review_parser(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser("review", help="Run deterministic checks + fresh isolated review.")
    p.add_argument("slug", help="Feature slug.")
    p.add_argument("--root", default=".", help="Project root directory.")
    p.add_argument("--runner", default=None, help="Runner: auto, zrb, claude, codex, agy.")
    p.add_argument("--deterministic-only", action="store_true", help="Skip LLM judgement pass.")
    p.add_argument("--no-tests", action="store_true", help="Skip configured shell test gates.")
    p.add_argument("--no-write", action="store_true", help="Do not write review report file.")
    p.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")
    p.set_defaults(handler=_handle_review)


def _handle_check(args: argparse.Namespace) -> int:
    report = run_checks(
        Path(args.root).resolve(),
        only_feature=args.feature,
        with_tests=args.with_tests,
        with_map_checkers=not args.no_map,
        with_external_gates=not args.no_external,
    )
    if args.feature is None:
        report_garden_debt(Path(args.root).resolve(), report)
    if args.as_json:
        print(format_json_payload(report.to_dict(strict=args.strict)))
    else:
        print(format_check_report_text(report, verbose=args.verbose))
    return report.get_exit_code(strict=args.strict)


def _handle_validate(args: argparse.Namespace) -> int:
    forwarded = ["--root", args.root]
    if args.feature:
        forwarded.extend(["--feature", args.feature])
    if args.strict:
        forwarded.append("--strict")
    if args.as_json:
        forwarded.append("--json")
    if args.verbose:
        forwarded.append("--verbose")
    for pattern in args.exclude:
        forwarded.extend(["--exclude", pattern])
    if args.relax_tag_roles:
        forwarded.append("--relax-tag-roles")
    return traceability_engine.main(forwarded)


def _handle_init(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    result = run_init_scaffolding(root, dry_run=args.dry_run)
    if args.as_json:
        print(format_json_payload(result.to_dict()))
    else:
        print("copied=%d skipped=%d" % (len(result.copied), len(result.skipped)))
        if result.stack.get("languages"):
            print("detected stack: %s" % ", ".join(result.stack["languages"]))
        for item in get_tooling_recommendations(root):
            print("lint for %s: %s — %s" % (item["language"], item["linter"], item["install"]))
        for err in result.errors:
            print("ERROR: %s" % err, file=sys.stderr)
    return EXIT_ERRORS if result.errors else EXIT_CLEAN


def _handle_key_claim(args: argparse.Namespace) -> int:
    ok, message = claim_feature_key(Path(args.root).resolve(), args.feature_key, args.slug)
    if args.as_json:
        print(format_json_payload({"ok": ok, "message": message}))
    else:
        print(message)
    return EXIT_CLEAN if ok else EXIT_ERRORS


def _handle_promote(args: argparse.Namespace) -> int:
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


def _handle_ratchet_update(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    report = run_checks(root, apply_ratchet_baseline=False, with_map_checkers=False)
    counts = report.get_counts()
    if counts["errors"]:
        message = "Refusing to record a baseline: %d error(s) remain; fix them first."
        print(message % counts["errors"], file=sys.stderr)
        return EXIT_ERRORS
    counts = write_ratchet_baseline(root, report)
    if args.as_json:
        print(format_json_payload({"counts": counts}))
    else:
        print("Updated .sdlc/ratchet.json: %s" % (counts or "clean (0 baselines)"))
    return EXIT_CLEAN


def _handle_implement(args: argparse.Namespace) -> int:
    result = run_implement_workflow(
        Path(args.root).resolve(),
        args.slug,
        runner_name=args.runner,
        plan_only=args.plan_only,
        allow_nested=args.allow_nested,
        with_tests=not args.no_tests,
    )
    if args.as_json:
        print(format_json_payload(result.to_dict()))
    else:
        print("implement %s: %s (attempts=%d)" % (result.slug, result.message, result.attempts))
        if result.prompt and args.plan_only:
            print("\n" + result.prompt)
    return result.exit_code


def _handle_review(args: argparse.Namespace) -> int:
    result = run_review_workflow(
        Path(args.root).resolve(),
        args.slug,
        runner_name=args.runner,
        deterministic_only=args.deterministic_only,
        with_tests=not args.no_tests,
        write_report=not args.no_write,
    )
    if args.as_json:
        print(format_json_payload(result.to_dict()))
    else:
        print(
            "review %s: %s (provenance=%s, report=%s)"
            % (result.slug, result.verdict, result.provenance, result.report_path or "none")
        )
    return result.exit_code


def _get_cli_version() -> str:
    try:
        return "zrb-sdlc-skill %s" % importlib.metadata.version("zrb-sdlc-skill")
    except importlib.metadata.PackageNotFoundError:
        return "zrb-sdlc-skill (uninstalled source checkout)"

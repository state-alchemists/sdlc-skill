"""`sdlc check`, `sdlc validate`, and `sdlc ratchet`: deterministic quality gates."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-001, CLI:REQ-006

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import sdlc.traceability as traceability_engine
from sdlc.checks.finding import EXIT_CLEAN, EXIT_ERRORS
from sdlc.checks.ratchet import write_ratchet_baseline
from sdlc.checks.runner import run_checks
from sdlc.cli.formatters import format_check_report_text, format_json_payload
from sdlc.garden.weeds import report_garden_debt


def add_check_parser(sub: argparse._SubParsersAction) -> None:
    """Register `sdlc check`."""
    p = sub.add_parser("check", help="Run all deterministic SDLC and shape gates.")
    p.add_argument("--root", default=".", help="Project root directory.")
    p.add_argument(
        "--feature", default=None, help="Restrict findings to one feature slug."
    )
    p.add_argument(
        "--diff",
        nargs="?",
        const="HEAD",
        default=None,
        metavar="REF",
        help="Check only files changed against REF (default: HEAD + untracked).",
    )
    p.add_argument(
        "--paths",
        action="append",
        default=[],
        metavar="PATH_OR_GLOB",
        help="Restrict findings to matching paths or globs (repeatable).",
    )
    p.add_argument("--strict", action="store_true", help="Exit 1 on warnings.")
    p.add_argument(
        "--with-tests", action="store_true", help="Run configured test/lint gates."
    )
    p.add_argument("--no-map", action="store_true", help="Skip the .sdlc/map checkers.")
    p.add_argument(
        "--no-external", action="store_true", help="Skip semgrep and lizard gates."
    )
    p.add_argument(
        "--verbose",
        action="store_true",
        help="Print every INFO finding, not a summary.",
    )
    p.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    p.set_defaults(handler=handle_check)


def handle_check(args: argparse.Namespace) -> int:
    """Run every gate, report garden debt, and return the report's exit code."""
    report = run_checks(
        Path(args.root).resolve(),
        only_feature=args.feature,
        with_tests=args.with_tests,
        with_map_checkers=not args.no_map,
        with_external_gates=not args.no_external,
        diff_ref=args.diff,
        only_paths=args.paths or None,
    )
    if args.feature is None:
        report_garden_debt(Path(args.root).resolve(), report)
    if args.as_json:
        print(format_json_payload(report.to_dict(strict=args.strict)))
    else:
        print(format_check_report_text(report, verbose=args.verbose))
    return report.get_exit_code(strict=args.strict)


def add_validate_parser(sub: argparse._SubParsersAction) -> None:
    """Register `sdlc validate`."""
    p = sub.add_parser(
        "validate", help="Run traceability, EARS, and ID-hygiene checks only."
    )
    p.add_argument("--root", default=".", help="Project root directory.")
    p.add_argument(
        "--feature", default=None, help="Restrict findings to one feature slug."
    )
    p.add_argument(
        "--diff",
        nargs="?",
        const="HEAD",
        default=None,
        metavar="REF",
        help="Check only files changed against REF (default: HEAD + untracked).",
    )
    p.add_argument(
        "--paths",
        action="append",
        default=[],
        metavar="PATH_OR_GLOB",
        help="Restrict findings to matching paths or globs (repeatable).",
    )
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
    p.add_argument(
        "--verbose",
        action="store_true",
        help="Print every INFO finding, not a summary.",
    )
    p.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    p.set_defaults(handler=handle_validate)


def handle_validate(args: argparse.Namespace) -> int:
    """Forward the validate flags to the traceability engine and return its exit code."""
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


def add_ratchet_parser(sub: argparse._SubParsersAction) -> None:
    """Register `sdlc ratchet update`."""
    p = sub.add_parser("ratchet", help="Manage .sdlc/ratchet.json shape baselines.")
    ratchet_sub = p.add_subparsers(dest="ratchet_command")
    update = ratchet_sub.add_parser(
        "update", help="Record current shape warning counts as baseline."
    )
    update.add_argument("--root", default=".", help="Project root directory.")
    update.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    update.set_defaults(handler=handle_ratchet_update)


def handle_ratchet_update(args: argparse.Namespace) -> int:
    """Refuse to record a baseline while errors remain, then write the counts."""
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

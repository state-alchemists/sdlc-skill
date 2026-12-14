"""`sdlc map` subcommands: install the map bundle and run its checkers."""

# SPEC: .sdlc/specs/map/spec.md
# IMPLEMENTS: MAP:REQ-001, MAP:REQ-002, MAP:REQ-003

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sdlc.checks.finding import EXIT_CLEAN, EXIT_ERRORS
from sdlc.checks.runner import MAP_RUNNER_RELATIVE_PATH, run_map_checkers
from sdlc.cli.formatters import format_json_payload
from sdlc.map.installer import run_map_installation
from sdlc.map.survey import format_survey_text, collect_repository_survey


def add_map_parser(sub: argparse._SubParsersAction) -> None:
    """Register `sdlc map init`, `sdlc map check`, and `sdlc map survey`."""
    p = sub.add_parser("map", help="Install, survey, and check the project's code map.")
    map_sub = p.add_subparsers(dest="map_command")

    survey = map_sub.add_parser(
        "survey", help="Read-only survey of entry points, tree, docs, and tooling."
    )
    survey.add_argument("--root", default=".", help="Project root directory.")
    survey.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    survey.set_defaults(handler=handle_map_survey)

    init = map_sub.add_parser("init", help="Install missing .sdlc/map/ assets.")
    init.add_argument("--root", default=".", help="Project root directory.")
    init.add_argument("--dry-run", action="store_true", help="Preview without writing.")
    init.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    init.set_defaults(handler=handle_map_init)

    check = map_sub.add_parser(
        "check", help="Run the map checkers and their self-test."
    )
    check.add_argument("--root", default=".", help="Project root directory.")
    check.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    check.set_defaults(handler=handle_map_check)


def handle_map_survey(args: argparse.Namespace) -> int:
    """Print a deterministic read-only survey of the target repository."""
    survey = collect_repository_survey(Path(args.root).resolve())
    if args.as_json:
        print(format_json_payload(survey))
    else:
        print(format_survey_text(survey))
    return EXIT_CLEAN


def handle_map_init(args: argparse.Namespace) -> int:
    """Copy missing map assets and report what was copied, skipped, or failed."""
    result = run_map_installation(Path(args.root).resolve(), dry_run=args.dry_run)
    if args.as_json:
        print(format_json_payload(result.to_dict()))
    else:
        print("copied=%d skipped=%d" % (len(result.copied), len(result.skipped)))
        for error in result.errors:
            print("ERROR: %s" % error, file=sys.stderr)
    return EXIT_ERRORS if result.errors else EXIT_CLEAN


def handle_map_check(args: argparse.Namespace) -> int:
    """Run the installed map runner and its self-test, mapping the worst exit."""
    gates = run_map_checkers(Path(args.root).resolve())
    if not gates:
        print(
            "No map installed at .sdlc/map/; run `sdlc map init` first.",
            file=sys.stderr,
        )
        return EXIT_ERRORS
    exit_code = _get_worst_exit_code([gate.exit_code for gate in gates])
    if args.as_json:
        print(
            format_json_payload(
                {
                    "gates": [gate.to_dict() for gate in gates],
                    "exit_code": exit_code,
                }
            )
        )
        return exit_code
    for gate in gates:
        print("== %s" % gate.command)
        if gate.output:
            print(gate.output)
    return exit_code


def _get_worst_exit_code(codes: list) -> int:
    """Map checker exits keep their own meaning: 2 drift, 1 finding, 0 clean."""
    if 2 in codes:
        return 2
    if 1 in codes:
        return 1
    return EXIT_CLEAN

"""`sdlc implement` and `sdlc review`: run the bounded agent workflows."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-008, CLI:REQ-009

from __future__ import annotations

import argparse
from pathlib import Path

from sdlc.cli.formatters import format_json_payload
from sdlc.workflow.implement import run_implement_workflow
from sdlc.workflow.review import run_review_workflow


def add_implement_parser(sub: argparse._SubParsersAction) -> None:
    """Register `sdlc implement`."""
    p = sub.add_parser(
        "implement", help="Run bounded implementation loop with .sdlc/ guard."
    )
    p.add_argument("slug", help="Feature slug.")
    p.add_argument("--root", default=".", help="Project root directory.")
    p.add_argument(
        "--runner", default=None, help="Runner: auto, zrb, claude, codex, agy."
    )
    p.add_argument(
        "--plan-only", action="store_true", help="Print assembled prompt only."
    )
    p.add_argument(
        "--allow-nested", action="store_true", help="Allow nested agent spawn."
    )
    p.add_argument(
        "--no-tests", action="store_true", help="Skip configured shell test gates."
    )
    p.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    p.set_defaults(handler=handle_implement)


def handle_implement(args: argparse.Namespace) -> int:
    """Run the implementation workflow and print its result."""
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
        print(
            "implement %s: %s (attempts=%d)"
            % (result.slug, result.message, result.attempts)
        )
        if result.prompt and args.plan_only:
            print("\n" + result.prompt)
    return result.exit_code


def add_review_parser(sub: argparse._SubParsersAction) -> None:
    """Register `sdlc review`."""
    p = sub.add_parser(
        "review", help="Run deterministic checks + fresh isolated review."
    )
    p.add_argument("slug", help="Feature slug.")
    p.add_argument("--root", default=".", help="Project root directory.")
    p.add_argument(
        "--runner", default=None, help="Runner: auto, zrb, claude, codex, agy."
    )
    p.add_argument(
        "--deterministic-only", action="store_true", help="Skip LLM judgement pass."
    )
    p.add_argument(
        "--no-tests", action="store_true", help="Skip configured shell test gates."
    )
    p.add_argument(
        "--no-write", action="store_true", help="Do not write review report file."
    )
    p.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    p.set_defaults(handler=handle_review)


def handle_review(args: argparse.Namespace) -> int:
    """Run the review workflow and print its verdict and provenance."""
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
            % (
                result.slug,
                result.verdict,
                result.provenance,
                result.report_path or "none",
            )
        )
    return result.exit_code

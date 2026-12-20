"""`sdlc weed` subcommands: record, list, and close garden weeds."""

# SPEC: .sdlc/specs/garden/spec.md
# IMPLEMENTS: ALIAS:REQ-004, GARDEN:REQ-001..004

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sdlc.checks.finding import EXIT_CLEAN, EXIT_ERRORS
from sdlc.cli.formatters import format_json_payload
from sdlc.garden.weeds import add_weed, close_weed, list_weeds


def add_weed_parser(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser(
        "weed",
        help="Record, list, or close a recorded correction.",
        description=(
            "A recorded correction is one mistake kept in .sdlc/weeds.json: what "
            "went wrong, where it was seen and the check that should now prevent "
            "it. `sdlc check` reports how many are still open."
        ),
    )
    weed_sub = p.add_subparsers(dest="weed_command")
    _add_weed_add_parser(weed_sub)
    _add_weed_list_parser(weed_sub)
    _add_weed_close_parser(weed_sub)


def handle_weed_add(args: argparse.Namespace) -> int:
    weed, message = add_weed(
        Path(args.root).resolve(), args.symptom, args.evidence, args.gate
    )
    if args.as_json:
        print(
            format_json_payload(
                {
                    "ok": weed is not None,
                    "message": message,
                    "weed": weed.to_dict() if weed else None,
                }
            )
        )
    else:
        print(message)
    return EXIT_CLEAN if weed is not None else EXIT_ERRORS


def handle_weed_list(args: argparse.Namespace) -> int:
    weeds, errors = list_weeds(Path(args.root).resolve(), status=args.status)
    if args.as_json:
        print(
            format_json_payload(
                {"weeds": [weed.to_dict() for weed in weeds], "errors": errors}
            )
        )
    else:
        for error in errors:
            print("ERROR: %s" % error, file=sys.stderr)
        if not weeds and not errors:
            print("No weeds recorded.")
        for weed in weeds:
            print(
                "%s  %-6s  %-18s  %s  %s"
                % (weed.weed_id, weed.status, weed.gate, weed.evidence, weed.symptom)
            )
    return EXIT_ERRORS if errors else EXIT_CLEAN


def handle_weed_close(args: argparse.Namespace) -> int:
    ok, message = close_weed(Path(args.root).resolve(), args.weed_id)
    if args.as_json:
        print(format_json_payload({"ok": ok, "message": message}))
    else:
        print(message)
    return EXIT_CLEAN if ok else EXIT_ERRORS


def _add_weed_add_parser(weed_sub: argparse._SubParsersAction) -> None:
    add = weed_sub.add_parser(
        "add",
        help="Record one correction and the gate it needs.",
        description=(
            "Record one correction: what went wrong, where it was seen and the "
            "check that should catch it. A symptom already recorded is refused "
            "and its id named."
        ),
    )
    add.add_argument("symptom", help="What went wrong, in one sentence.")
    add.add_argument("--evidence", required=True, help="file:line where it was seen.")
    add.add_argument("--gate", required=True, help="Check that prevents recurrence.")
    add.add_argument("--root", default=".", help="Project root directory.")
    add.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    add.set_defaults(handler=handle_weed_add)


def _add_weed_list_parser(weed_sub: argparse._SubParsersAction) -> None:
    listing = weed_sub.add_parser(
        "list",
        help="Show the recorded corrections.",
        description="Show the recorded corrections: all, only open, or only closed.",
    )
    listing.add_argument(
        "--status",
        choices=("open", "pruned"),
        default=None,
        help="Show only open corrections, or only closed ones (pruned).",
    )
    listing.add_argument("--root", default=".", help="Project root directory.")
    listing.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    listing.set_defaults(handler=handle_weed_list)


def _add_weed_close_parser(weed_sub: argparse._SubParsersAction) -> None:
    close = weed_sub.add_parser(
        "close",
        help="Mark a recorded correction closed.",
        description=(
            "Mark a recorded correction closed, once its check fails on the old "
            "pattern and the pattern is gone. The record stays."
        ),
    )
    close.add_argument("weed_id", help="Id of the recorded correction, e.g. WEED-001.")
    close.add_argument("--root", default=".", help="Project root directory.")
    close.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    close.set_defaults(handler=handle_weed_close)

"""`sdlc status` and `sdlc adopt`: where the project stands, and how to adopt it."""

# SPEC: .sdlc/specs/project-status/spec.md
# IMPLEMENTS: IMPORT:REQ-001..003, IMPORT:REQ-009, STATUS:REQ-005, STATUS:REQ-006,
#   STATUS:REQ-008, STATUS:REQ-009

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List

from sdlc.adopt.importer import KINDS, import_project
from sdlc.adopt.survey import build_survey
from sdlc.checks.finding import EXIT_CLEAN, EXIT_ERRORS
from sdlc.cli.formatters import format_json_payload
from sdlc.status.feature import get_feature_status
from sdlc.status.route import format_count, format_step, get_project_status

NEXT_BLOCK_COLUMN = 32


def add_status_parser(sub: argparse._SubParsersAction) -> None:
    """Register `sdlc status`."""
    p = sub.add_parser(
        "status",
        help="Say where the project stands and which skill to run next.",
    )
    p.add_argument("--root", default=".", help="Project root directory.")
    p.add_argument(
        "--next",
        action="store_true",
        dest="only_next",
        help="Print only the next step.",
    )
    p.add_argument(
        "--feature", default=None, help="Say whether a new spec or a delta applies."
    )
    p.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    p.set_defaults(handler=handle_status)


def handle_status(args: argparse.Namespace) -> int:
    """Print the status in the requested form. Always exits 0: `check` is the gate."""
    root = Path(args.root).resolve()
    payload, specs = get_project_status(root)
    if args.feature:
        payload["feature"] = get_feature_status(root, args.feature, specs)
    if args.only_next:
        print(format_next_block(payload["next"]))
    elif args.as_json:
        print(format_json_payload(payload))
    else:
        print(format_status_text(payload))
    return EXIT_CLEAN


def format_next_block(next_step: Any) -> str:
    """Render the next step as the Session handoff action block."""
    if next_step is None:
        return "Next:\n  nothing due"
    command = "/" + format_step(next_step["skill"], next_step["args"])
    return "Next:\n  [ ] %s %s" % (command.ljust(NEXT_BLOCK_COLUMN), next_step["why"])


def format_status_text(payload: Dict[str, Any]) -> str:
    """Render the status for a person: states, facts, then the next step."""
    facts = payload["facts"]
    lines = [
        "State: %s" % (", ".join(payload["state"]) or "none"),
        "Facts: %s, %s, %d traced; specs: %d draft, %d approved; tests not run"
        % (
            format_count(facts["source"], "source file"),
            format_count(facts["tests"], "test file"),
            facts["traced"],
            facts["specs"]["draft"],
            facts["specs"]["approved"],
        ),
    ]
    lines += ["Foreign: %(kind)s %(path)s" % item for item in facts["foreign"]]
    lines += _format_feature_lines(payload.get("feature"))
    lines += format_next_block(payload["next"]).splitlines()
    if payload["then"]:
        lines.append("Then: %s" % "; ".join(payload["then"]))
    if payload["read"]:
        lines.append("Read: %s" % ", ".join(payload["read"]))
    return "\n".join(lines)


def add_adopt_parser(sub: argparse._SubParsersAction) -> None:
    """Register `sdlc adopt survey` and `sdlc adopt import`."""
    p = sub.add_parser(
        "adopt", help="Survey code to adopt, or import specs from other tools."
    )
    adopt_sub = p.add_subparsers(dest="adopt_command")
    survey = adopt_sub.add_parser(
        "survey", help="Read-only: the subsystems to adopt and the order to do it in."
    )
    imported = adopt_sub.add_parser(
        "import", help="Import specs from another tool, or move the old layout."
    )
    imported.add_argument("kind", choices=KINDS, help="Where the specs come from.")
    imported.add_argument(
        "path", nargs="?", default=None, help="Only the spec at this path."
    )
    imported.add_argument(
        "--dry-run", action="store_true", help="Preview without writing."
    )
    for command, handler in (
        (survey, handle_adopt_survey),
        (imported, handle_adopt_import),
    ):
        command.add_argument("--root", default=".", help="Project root directory.")
        command.add_argument(
            "--json", action="store_true", dest="as_json", help="Emit JSON output."
        )
        command.set_defaults(handler=handler)


def handle_adopt_survey(args: argparse.Namespace) -> int:
    """Print the subsystems to adopt, most depended-upon first. Writes nothing."""
    survey = build_survey(Path(args.root).resolve())
    if args.as_json:
        print(format_json_payload(survey))
        return EXIT_CLEAN
    for number, item in enumerate(survey["subsystems"], 1):
        print(
            "%d. %-24s %4s %6d lines %4d tagged %4d imported from elsewhere"
            % (
                number,
                item["path"],
                format_count(item["files"], "file"),
                item["lines"],
                item["tagged"],
                item["inbound"],
            )
        )
    print(format_next_block(survey["next"]))
    return EXIT_CLEAN


def handle_adopt_import(args: argparse.Namespace) -> int:
    """Import one kind of foreign spec, or move the legacy layout."""
    ok, message, payload = import_project(
        Path(args.root).resolve(), args.kind, args.path, args.dry_run
    )
    if args.as_json:
        print(format_json_payload(dict(payload, ok=ok, message=message)))
    else:
        print(message, file=sys.stdout if ok else sys.stderr)
    return EXIT_CLEAN if ok else EXIT_ERRORS


def _format_feature_lines(feature: Any) -> List[str]:
    if not feature:
        return []
    return [
        "Feature %s: %s applies; key %s; next free ID %s"
        % (feature["slug"], feature["applies"], feature["key"], feature["next_req"])
    ]

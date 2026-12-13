"""`sdlc install`: put the shipped skills into a harness's skills directory."""

# SPEC: .sdlc/specs/install-command/spec.md
# IMPLEMENTS: INSTALL:REQ-001, INSTALL:REQ-002, INSTALL:REQ-003, INSTALL:REQ-004, INSTALL:REQ-006, INSTALL:NFR-001, INST:REQ-008

from __future__ import annotations

import argparse
from pathlib import Path
from typing import List, Sequence, Tuple

from sdlc.installer.install import run_install
from sdlc.installer.registry import HARNESS_IDS, is_known_harness

EXIT_USAGE = 2


class UnknownHarness(ValueError):
    """A harness id this package has no skills directory for."""


def add_install_parser(sub: argparse._SubParsersAction) -> None:
    """Register `sdlc install` and its flags."""
    p = sub.add_parser(
        "install",
        help="Install the shipped skills into an AI coding harness.",
        description=(
            "Copy this package's sdlc-* skills into each named harness's skills "
            "directory. With no --harness and no --dir, only harnesses whose home "
            "already exists are installed into."
        ),
    )
    p.add_argument(
        "--harness",
        action="append",
        default=[],
        metavar="ID",
        help='Harness to install into, comma-separated or repeated; "all" for every known one.',
    )
    p.add_argument(
        "--dir",
        action="append",
        default=[],
        metavar="PATH",
        help="An arbitrary skills directory, such as a project-scoped .claude/skills (repeatable).",
    )
    p.add_argument(
        "--uninstall", action="store_true", help="Remove this package's skills instead."
    )
    p.add_argument(
        "--keep-legacy",
        action="store_true",
        dest="keep_legacy",
        help="Leave copies at superseded skills directories in place.",
    )
    p.add_argument(
        "--dry-run", action="store_true", dest="dry_run", help="Print actions only."
    )
    p.add_argument(
        "--install-cli",
        action="store_true",
        dest="install_cli",
        help="Also install the sdlc command with pipx or pip.",
    )
    p.add_argument(
        "--list",
        action="store_true",
        dest="list_harnesses",
        help="Print every known harness id.",
    )
    p.add_argument(
        "--root",
        default=None,
        help="Checkout to install the CLI from, when there is one.",
    )
    p.set_defaults(handler=handle_install)


def handle_install(args: argparse.Namespace) -> int:
    """Resolve the harnesses, then run the install, uninstall or listing."""
    if args.list_harnesses:
        print(" ".join(HARNESS_IDS))
        return 0
    try:
        harnesses = resolve_harnesses(args.harness)
    except UnknownHarness as error:
        print(f"[sdlc install] Unknown harness: {error}")
        return EXIT_USAGE
    root = Path(args.root) if args.root else None
    return run_install(
        harnesses,
        args.dir,
        uninstall=args.uninstall,
        keep_legacy=args.keep_legacy,
        dry_run=args.dry_run,
        with_cli=args.install_cli,
        root=root,
    )


def resolve_harnesses(requests: Sequence[str]) -> Tuple[str, ...]:
    """Every harness id named by *requests*, with `all` expanded and duplicates dropped.

    Raises UnknownHarness on the first id this package does not know, before
    anything has been written: a half-installed run is worse than a refusal.
    """
    selected: List[str] = []
    for request in requests:
        for name in request.split(","):
            harness_id = name.strip()
            if not harness_id:
                continue
            if harness_id == "all":
                selected.extend(HARNESS_IDS)
                continue
            if not is_known_harness(harness_id):
                raise UnknownHarness(harness_id)
            selected.append(harness_id)
    return tuple(dict.fromkeys(selected))

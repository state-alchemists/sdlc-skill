"""Top-level `sdlc` CLI argument parser and command dispatcher."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-010, CLI:NFR-001

from __future__ import annotations

import argparse
import importlib.metadata
from typing import List, Optional

from sdlc.checks.finding import EXIT_CLEAN
from sdlc.cli.commands.artifacts import (
    add_init_parser,
    add_key_parser,
    add_promote_parser,
    add_spec_parser,
    add_tag_parser,
)
from sdlc.cli.commands.checks import (
    add_check_parser,
    add_ratchet_parser,
    add_validate_parser,
)
from sdlc.cli.commands.config import add_config_parser
from sdlc.cli.commands.install import add_install_parser
from sdlc.cli.commands.map import add_map_parser
from sdlc.cli.commands.show import add_rules_parser, add_show_parser
from sdlc.cli.commands.status import add_adopt_parser, add_status_parser
from sdlc.cli.commands.weed import add_weed_parser
from sdlc.cli.commands.workflow import add_implement_parser, add_review_parser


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
    add_check_parser(sub)
    add_validate_parser(sub)
    add_config_parser(sub)
    add_init_parser(sub)
    add_key_parser(sub)
    add_promote_parser(sub)
    add_spec_parser(sub)
    add_tag_parser(sub)
    add_ratchet_parser(sub)
    add_implement_parser(sub)
    add_review_parser(sub)
    add_weed_parser(sub)
    add_map_parser(sub)
    add_show_parser(sub)
    add_rules_parser(sub)
    add_status_parser(sub)
    add_adopt_parser(sub)
    add_install_parser(sub)
    return parser


def _get_cli_version() -> str:
    try:
        return "zrb-sdlc-skill %s" % importlib.metadata.version("zrb-sdlc-skill")
    except importlib.metadata.PackageNotFoundError:
        return "zrb-sdlc-skill (uninstalled source checkout)"

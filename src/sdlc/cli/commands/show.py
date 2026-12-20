"""`sdlc show` prints a shipped asset; `sdlc rules` prints one section of the rules."""

# SPEC: .sdlc/specs/assets/spec.md
# IMPLEMENTS: ASSET:REQ-001, ASSET:REQ-002, ASSET:REQ-003, ASSET:REQ-004, ASSET:REQ-005,
#   ASSET:REQ-006, ASSET:REQ-007

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path, PurePosixPath
from typing import List, Optional, Tuple

from sdlc.checks.finding import EXIT_CLEAN, EXIT_ERRORS
from sdlc.cli.formatters import format_json_payload
from sdlc.config.loader import get_bundled_assets_root

RULE_DOCUMENTS = ("CONVENTIONS.md", "ANNOTATION.md")
Section = Tuple[str, str, str]  # (topic, document, text)


def add_show_parser(sub: argparse._SubParsersAction) -> None:
    """Register `sdlc show <path>`."""
    p = sub.add_parser("show", help="Print a shipped asset before it is installed.")
    p.add_argument("asset", help="Path inside the asset bundle, e.g. CONVENTIONS.md.")
    p.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    p.set_defaults(handler=handle_show)


def handle_show(args: argparse.Namespace) -> int:
    """Print the requested asset, or explain why it cannot be shown."""
    asset_path = get_asset_path(args.asset)
    if asset_path is None:
        message = "No shipped asset at '%s'." % args.asset
        if args.as_json:
            print(format_json_payload({"ok": False, "message": message}))
        else:
            print(message, file=sys.stderr)
        return EXIT_ERRORS
    content = asset_path.read_text(encoding="utf-8")
    if args.as_json:
        print(format_json_payload({"ok": True, "path": args.asset, "content": content}))
    else:
        print(content, end="" if content.endswith("\n") else "\n")
    return EXIT_CLEAN


def get_asset_path(asset: str) -> Optional[Path]:
    """Resolve `asset` inside the bundle, or None when absent or unsafe."""
    relative = PurePosixPath(asset)
    if relative.is_absolute() or ".." in relative.parts or not relative.parts:
        return None
    root = get_bundled_assets_root().resolve()
    candidate = (root / Path(*relative.parts)).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    return candidate if candidate.is_file() else None


def add_rules_parser(sub: argparse._SubParsersAction) -> None:
    """Register `sdlc rules [topic]`."""
    p = sub.add_parser(
        "rules", help="Print one section of CONVENTIONS.md or ANNOTATION.md."
    )
    p.add_argument(
        "topic", nargs="?", help="Section anchor (e.g. legacy-layout) or one word."
    )
    p.add_argument("--root", default=".", help="Project root directory.")
    p.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON output."
    )
    p.set_defaults(handler=handle_rules)


def handle_rules(args: argparse.Namespace) -> int:
    """Print the matching section, or every topic when none is named."""
    sections = get_rule_sections(Path(args.root))
    if not args.topic:
        topics = [{"topic": topic, "source": source} for topic, source, _ in sections]
        if args.as_json:
            print(format_json_payload({"ok": True, "topics": topics}))
        else:
            for item in topics:
                print("%-34s %s" % (item["topic"], item["source"]))
        return EXIT_CLEAN
    matches = find_rule_sections(sections, args.topic)
    if len(matches) != 1:
        return _report_unmatched_topic(args, matches or sections, bool(matches))
    topic, source, text = matches[0]
    if args.as_json:
        payload = {"ok": True, "topic": topic, "source": source, "content": text}
        print(format_json_payload(payload))
    else:
        print(text, end="" if text.endswith("\n") else "\n")
    return EXIT_CLEAN


def get_rule_sections(root: Path) -> List[Section]:
    """Every `## ` section of the rule documents, the project's copy first."""
    sections: List[Section] = []
    for name in RULE_DOCUMENTS:
        own = root / ".sdlc" / name
        path = own if own.is_file() else get_bundled_assets_root() / name
        if not path.is_file():
            continue
        parts = re.split(r"(?m)^(?=## )", path.read_text(encoding="utf-8"))
        for part in parts[1:]:
            heading = part.splitlines()[0][3:]
            sections.append((get_heading_anchor(heading), name, part.rstrip() + "\n"))
    return sections


def get_heading_anchor(heading: str) -> str:
    """GitHub's anchor for a heading: `Dates & approval tiers` → `dates--approval-tiers`."""
    kept = re.sub(r"[^\w\- ]", "", heading.strip().lower())
    return kept.replace(" ", "-")


def find_rule_sections(sections: List[Section], topic: str) -> List[Section]:
    """Match an exact anchor (optionally `FILE.md#anchor`), else one whole word."""
    document, _, anchor = topic.rpartition("#")
    wanted = [s for s in sections if not document or s[1] == document]
    exact = [s for s in wanted if s[0] == anchor.lower()]
    if exact:
        return exact
    return [s for s in wanted if anchor.lower() in s[0].split("-")]


def _report_unmatched_topic(
    args: argparse.Namespace, candidates, ambiguous: bool
) -> int:
    """Exit 2 naming the topics to choose from."""
    lead = "Several topics match" if ambiguous else "No rules topic matches"
    names = ", ".join(topic for topic, _, _ in candidates)
    message = "%s '%s'. Topics: %s" % (lead, args.topic, names)
    if args.as_json:
        print(format_json_payload({"ok": False, "message": message}))
    else:
        print(message, file=sys.stderr)
    return EXIT_ERRORS

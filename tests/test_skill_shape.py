#!/usr/bin/env python3
"""Static invariants over the shape of the skills: five parts, short, plain words."""

# SPEC: .sdlc/specs/skill-prompts/spec.md
# COVERS: SKILL:REQ-011, SKILL:REQ-031..033, SKILL:UT-010, SKILL:UT-029..031

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from harness import run_cases
from test_skill_prompts import (
    ASSETS_DIRECTORY,
    REPOSITORY_ROOT,
    get_section,
    get_skill_path,
    get_skill_paths,
    read_text,
)

JARGON_PATTERN = re.compile(
    r"\bTier[- ]?[123]\b|\bMode [ABC]\b|\b[Gg]arden\b|\b[Tt]end\b"
    r"|\b[Bb]og\b|\b[Dd]eadfall\b|\b[Tt]rails?\b|\b[Ss]eams?\b|\b[Aa]rrivals?\b"
    r"|\bPLANT\b|\b[Pp]lants?\b|\b[Rr]atchet\b|\b[Ww]eeds?\b|S-I-D|A/HC/LC|\bP[0-9]\b"
)


def case_every_skill_takes_the_five_parts():
    """Every skill has: when to use, step 0 `sdlc status --json`, steps, rules, handoff."""
    offenders = []
    for skill_name, path in get_skill_paths():
        text = read_text(path)
        for heading in ("## When to use", "## Steps", "## Rules", "## Handoff"):
            if "\n%s\n" % heading not in text:
                offenders.append("%s: no `%s`" % (skill_name, heading))
        steps = get_section(text, "## Steps")
        first = [line for line in steps.splitlines() if line.strip()][:1]
        if not first or not re.match(r"0\. .*sdlc status --json", first[0]):
            offenders.append("%s: step 0 is not `sdlc status --json`" % skill_name)
        if "sdlc rules " not in get_section(text, "## Rules"):
            offenders.append("%s: Rules names no `sdlc rules <topic>`" % skill_name)
        if "not " not in get_section(text, "## When to use").lower():
            offenders.append("%s: When to use says when not to" % skill_name)
    assert not offenders, "; ".join(offenders)


def case_no_skill_pre_loads_a_document():
    """No skill opens by reading a document or points at a `§` of one."""
    offenders = []
    for skill_name, path in get_skill_paths():
        text = read_text(path)
        before_steps = text.split("## Steps")[0]
        if re.search(r"\bRead\b[^\n]*`", before_steps.split("# Skill:")[-1]):
            offenders.append("%s: reads a document before step 0" % skill_name)
        if "§" in text or re.search(r"Read `\.sdlc/(CONVENTIONS|ANNOTATION)", text):
            offenders.append("%s: points at a document section" % skill_name)
    assert not offenders, "; ".join(offenders)


def case_skills_docs_and_help_use_plain_words():
    """No skill, README, shipped doc, map page template or `--help` text uses the old jargon."""
    sys.path.insert(0, os.path.join(REPOSITORY_ROOT, "src"))
    from sdlc.cli.app import create_argument_parser

    texts = {
        os.path.relpath(path, REPOSITORY_ROOT): read_text(path)
        for _, path in get_skill_paths()
    }
    for name in ("CONVENTIONS.md", "ANNOTATION.md"):
        texts[name] = read_text(os.path.join(ASSETS_DIRECTORY, name))
    # Headings of these two are anchors for `sdlc rules`, so they keep their names.
    anchored = set(texts) & {"CONVENTIONS.md", "ANNOTATION.md"}
    map_bundle = os.path.join(ASSETS_DIRECTORY, "map")
    for relative in ("MAP.md", "templates/map-page.md", "templates/story-page.md"):
        texts["map/" + relative] = read_text(os.path.join(map_bundle, relative))
    texts["README.md"] = read_text(os.path.join(REPOSITORY_ROOT, "README.md"))
    for name, parser in get_all_parsers(create_argument_parser()):
        texts["sdlc %s --help" % name] = strip_command_names(parser.format_help())
    offenders = []
    for name, text in texts.items():
        prose = re.sub(r"`[^`\n]*`", "", text)
        for line in prose.splitlines():
            if line.startswith("## ") and name in anchored:
                continue
            for match in JARGON_PATTERN.finditer(line):
                offenders.append("%s: %r" % (name, match.group(0)))
    assert not offenders, "; ".join(sorted(set(offenders)))


def strip_command_names(help_text):
    """Drop what names a command or file rather than describing it.

    The usage block, the name column of a command list and file names stay, since
    `sdlc weed` and `ratchet.json` keep their names.
    """
    kept = []
    in_usage = False
    for line in help_text.splitlines():
        if line.startswith("usage:"):
            in_usage = True
        elif not line.strip():
            in_usage = False
        if not in_usage:
            kept.append(re.sub(r"^\s+[{\w,-]+}?\s{2,}", "", line))
    text = re.sub(r"\{[\w,-]+\}", "", "\n".join(kept))
    return re.sub(r"\S*\.json\b", "", text)


def get_all_parsers(parser, prefix=""):
    """Yield (name, parser) for a parser and every sub-command parser under it."""
    yield prefix.strip(), parser
    for action in parser._actions:
        choices = getattr(action, "choices", None)
        sub_parsers = choices.items() if isinstance(choices, dict) else ()
        for name, sub in sub_parsers:
            if hasattr(sub, "format_help"):
                yield from get_all_parsers(sub, "%s %s" % (prefix, name))


def case_skills_stay_concise_and_route_to_cli():
    """Skills stay <= 60 lines and route build-lane mechanics to `sdlc`."""
    for skill_name, path in get_skill_paths():
        lines = len(read_text(path).splitlines())
        assert lines <= 60, "%s grew to %d lines (cap 60)" % (skill_name, lines)
    for skill_name, cmd in (
        ("sdlc-init", "sdlc init"),
        ("sdlc-spec", "sdlc spec new"),
        ("sdlc-implement", "sdlc implement"),
        ("sdlc-review", "sdlc review"),
        ("sdlc-spec", "sdlc promote"),
        ("sdlc", "sdlc status"),
    ):
        assert cmd in read_text(get_skill_path(skill_name)), "%s missing `%s`" % (
            skill_name,
            cmd,
        )


if __name__ == "__main__":
    sys.exit(run_cases(globals()))

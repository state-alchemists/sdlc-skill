"""Canonical uppercase EARS checks and the diagnostics that explain a miss."""

# SPEC: .sdlc/specs/validator/spec.md
# IMPLEMENTS: VAL:REQ-019, FIX:REQ-004

from __future__ import annotations

import re

from sdlc.traceability.files import get_next_id
from sdlc.traceability.patterns import (
    DEPRECATED_EARS_PATTERNS,
    DEPRECATED_LEADING_THEN_HINTS,
    EARS_LEADING_KEYWORDS,
    EARS_MAIN_CLAUSE_PATTERN,
    FIRST_WORD_PATTERN,
    LOWERCASE_EARS_KEYWORD_PATTERN,
    LOWERCASE_SHALL_PATTERN,
    NON_EARS_KEYWORD_HINTS,
    QUOTED_SPAN_PATTERN,
    SHALL_PATTERN,
    VAGUE_TERM_PATTERN,
)

EARS_FORMS_FIX = (
    "use one of: 'The <system> SHALL <response>', 'WHEN <trigger>, the <system> "
    "SHALL <response>', 'WHILE <state>, the <system> SHALL <response>', 'WHERE "
    "<feature>, the <system> SHALL <response>', 'IF <condition>, THEN the "
    "<system> SHALL <response>'"
)


def check_ears_syntax(requirement_texts, location, report, lines=None, used_ids=()):
    """ears — every requirement uses canonical EARS with an uppercase SHALL.

    Case-sensitive: `the system shall charge the card` is prose, not EARS.
    `lines` maps an ID to its spec line; `used_ids` are the IDs no split may reuse.
    """
    next_id = get_next_id(list(requirement_texts) + list(used_ids), "REQ")
    for requirement_id, raw_text in sorted(requirement_texts.items()):
        text = get_unquoted_text(raw_text)
        problem = _get_ears_keyword_problem(requirement_id, text, next_id)
        if problem is None:
            problem = _get_ears_shape_problem(requirement_id, text)
        if problem is not None:
            line = (lines or {}).get(requirement_id)
            report.add_warning(
                "ears",
                problem[0],
                "%s:%d" % (location, line) if line else location,
                problem[1],
            )


def get_deprecated_ears_hint(text):
    """Return the migration hint for the first deprecated pattern, else None."""
    for pattern, hint in DEPRECATED_EARS_PATTERNS:
        if pattern.search(text):
            return hint
    for keyword, hint in DEPRECATED_LEADING_THEN_HINTS:
        if is_deprecated_leading_then(text, keyword):
            return hint
    return None


def is_deprecated_leading_then(text, keyword):
    """True when `keyword` opens the requirement and owns the THEN that follows.

    A THEN with an IF, WHEN or WHILE between it and the keyword belongs to that
    clause rather than to the keyword, which is why the canonical composite
    `WHERE <feature>, IF <condition>, THEN ... SHALL ...` is not deprecated.
    """
    opening = re.match(r"\s*%s\b" % keyword, text)
    if not opening:
        return False
    then_match = re.search(r"\bTHEN\b", text)
    if not then_match:
        return False
    return not re.search(
        r"\b(?:IF|WHEN|WHILE)\b", text[opening.end() : then_match.start()]
    )


def get_unquoted_text(text):
    """Return the requirement with quoted and backticked spans blanked out."""
    return QUOTED_SPAN_PATTERN.sub(" ", text)


def get_ears_structure_problem(text):
    """Return True when no subject sits between the trigger and SHALL."""
    match = EARS_MAIN_CLAUSE_PATTERN.search(text)
    return not match or not match.group(1).strip()


def get_non_ears_leading_keyword(text):
    """Return an uppercase opening word that is not an EARS keyword, else None."""
    first_word_match = FIRST_WORD_PATTERN.match(text)
    if not first_word_match:
        return None
    first_word = first_word_match.group(1)
    if first_word in EARS_LEADING_KEYWORDS or first_word == "SHALL":
        return None
    return first_word


def _get_ears_keyword_problem(requirement_id, text, next_id="REQ-NNN"):
    """Return `(message, fix)` for a wrong or missing SHALL, or None when sound."""
    deprecated_hint = get_deprecated_ears_hint(text)
    if deprecated_hint:
        return (
            "%s uses deprecated EARS dialect (%s)." % (requirement_id, deprecated_hint),
            "rewrite it as the hint says: %s" % deprecated_hint,
        )
    lowercase_keyword = LOWERCASE_EARS_KEYWORD_PATTERN.match(text)
    if lowercase_keyword:
        word = lowercase_keyword.group(1)
        return (
            "%s opens with lowercase '%s' — EARS keywords are uppercase (%s)."
            % (requirement_id, word, word.upper()),
            "write %s in uppercase" % word.upper(),
        )
    if not SHALL_PATTERN.search(text):
        if LOWERCASE_SHALL_PATTERN.search(text):
            return (
                "%s uses lowercase 'shall' — EARS keywords are uppercase."
                % requirement_id,
                "write SHALL in uppercase",
            )
        return (
            "%s has no SHALL/EARS keyword — restate in canonical EARS."
            % requirement_id,
            EARS_FORMS_FIX,
        )
    shall_count = len(SHALL_PATTERN.findall(text))
    if shall_count > 1:
        return (
            "%s contains %d SHALL clauses — one requirement, one SHALL. Split it, "
            "keeping %s for the first." % (requirement_id, shall_count, requirement_id),
            "keep the first SHALL in %s and move the others into %s (next free id)"
            % (requirement_id, next_id),
        )
    return None


def _get_ears_shape_problem(requirement_id, text):
    """Return `(message, fix)` for a malformed or unverifiable clause, or None."""
    if get_ears_structure_problem(text):
        return (
            "%s has no subject before SHALL — write 'the <system> SHALL <response>'."
            % requirement_id,
            "name the system before SHALL: 'the <system> SHALL <response>'",
        )
    non_ears_keyword = get_non_ears_leading_keyword(text)
    if non_ears_keyword:
        hint = NON_EARS_KEYWORD_HINTS.get(non_ears_keyword)
        if hint:
            return (
                "%s opens with '%s', which is not an EARS keyword — use %s."
                % (requirement_id, non_ears_keyword, hint),
                "open it with %s" % hint,
            )
        return (
            "%s opens with '%s', which is not an EARS keyword — use WHEN, WHILE, "
            "WHERE, IF, or a ubiquitous 'The <system> SHALL ...'."
            % (requirement_id, non_ears_keyword),
            EARS_FORMS_FIX,
        )
    vague_match = VAGUE_TERM_PATTERN.search(text)
    if vague_match:
        return (
            "%s uses the unverifiable term '%s' — state a measurable target, "
            "or move it to the NFR table." % (requirement_id, vague_match.group(1)),
            "replace '%s' with a measurable target, or move it to the NFR table"
            % vague_match.group(1),
        )
    return None

"""Every regular expression and fixed vocabulary list the engine matches with."""

# SPEC: .sdlc/specs/validator/spec.md
# IMPLEMENTS: VAL:REQ-009, VAL:REQ-012, VAL:REQ-020, VAL:REQ-028, VAL:REQ-031

from __future__ import annotations

import re

# The template bolds the key, but a spec that drops the asterisks still declares
# one; the LINE pattern captures it so a malformed key reports as malformed.
_FEATURE_KEY_PREFIX = (
    r"^\s*(?:[-*+]\s*)?(?:\*\*|__)?Feature Key(?:\*\*|__)?\s*:\s*(?:\*\*|`)?\s*"
)


FEATURE_KEY_PATTERN = re.compile(_FEATURE_KEY_PREFIX + r"([A-Z][A-Z0-9_-]*)", re.M)


FEATURE_KEY_LINE_PATTERN = re.compile(_FEATURE_KEY_PREFIX + r"(\S+)", re.M)


FEATURE_KEY_TOKEN_PATTERN = re.compile(r"^[A-Z][A-Z0-9_-]*$")


# One ID shape for every parser: a prefix, a hyphen, an optional capital letter
# and digits (REQ-001, E2E-A001). Written once so no copy can drift.
_ID_SUFFIX = r"-[A-Z]?\d+"
_REQUIREMENT_PREFIXES = "REQ|NFR"
_TEST_PREFIXES = "UT|IT|E2E|PBT"


# An ID token, optionally key-prefixed: KEY:REQ-001 or REQ-001, optionally a
# range KEY:REQ-001..005 whose end is captured as written, so a bad one reports.
TAG_TOKEN_PATTERN = re.compile(
    r"\b(?:([A-Z][A-Z0-9_-]*):)?((?:%s|%s)%s)(?:\.\.([\w-]*)|\b)"
    % (_REQUIREMENT_PREFIXES, _TEST_PREFIXES, _ID_SUFFIX)
)


# A definition needs a list/table marker before the ID and a boundary after it.
REQUIREMENT_LINE_PATTERN = re.compile(
    r"^\s*(?:[-*+]|\|)\s*`?((?:%s)%s)`?\s*(?=[:(|]|$)(.*)$"
    % (_REQUIREMENT_PREFIXES, _ID_SUFFIX)
)


# A planned test is the FIRST cell of a table row; a test ID in prose, in a
# later column or in a header is a mention, not a plan row.
TEST_PLAN_ROW_ID_PATTERN = re.compile(
    r"^\s*\|[\s`*_]*((?:%s)%s)[\s`*_]*\|" % (_TEST_PREFIXES, _ID_SUFFIX)
)

# A separate legacy `test-plan.md` may be a list: an ID that OPENS a list item
# (`- UT-001 ...`, `2. \`UT-002\`: ...`) plans a test there; one inside the
# sentence is still a mention.
TEST_PLAN_LIST_ID_PATTERN = re.compile(
    r"^\s*(?:[-*+]|\d+[.)])\s+[`*_]*((?:%s)%s)\b" % (_TEST_PREFIXES, _ID_SUFFIX)
)


REQUIREMENT_ID_PATTERN = re.compile(
    r"\b((?:%s)%s)\b" % (_REQUIREMENT_PREFIXES, _ID_SUFFIX)
)


# The heading that owns the NFR table: NFR IDs are read only from its rows.
NFR_SECTION_HEADING_PATTERN = re.compile(
    r"^(#{2,4})\s+Non-Functional Requirements\b", re.I
)


AC_CITATION_PATTERN = re.compile(r"\b(AC-\d+)\b")


# The `(AC-NNN)` citation sits immediately after the ID, before the prose.
CITATION_PATTERN = re.compile(r"^\s*\(([^)]*)\)")


# The brief DEFINES an AC on a list or table line; a mention elsewhere does not.
AC_DEFINITION_PATTERN = re.compile(
    r"^\s*(?:[-*+]|\|)\s*(?:\[[ xX]\]\s*)?`?(AC-\d+)`?\s*(?=[:(|]|$)", re.M
)


# Anchored to the START of a comment body, so `# does NOT IMPLEMENTS: X` and
# `# REIMPLEMENTS:` are not claims.
ANCHORED_TAG_PATTERNS_BY_KIND = {
    "IMPLEMENTS": re.compile(r"^IMPLEMENTS:\s*(.+)"),
    "COVERS": re.compile(r"^COVERS:\s*(.+)"),
    "@sdlc": re.compile(r"^@sdlc\s+(.+)"),
}


# A skipped test still carries its COVERS: header; name the marker for the finding.
SKIP_MARKER_GROUPS = (
    (
        ".py",
        (
            ("pytest.mark.skip", r"pytest\.mark\.skip\b"),
            ("pytest.mark.xfail", r"pytest\.mark\.xfail\b"),
            ("pytest.mark.skipif", r"pytest\.mark\.skipif\b"),
            ("unittest skip", r"@(?:[A-Za-z_][A-Za-z0-9_.]*\.)?skip(?:If|Unless)?\b"),
            ("pytestmark", r"^[ \t]*pytestmark[ \t]*="),
        ),
    ),
    (
        ".js .jsx .mjs .cjs .ts .tsx .vue .svelte",
        (
            (
                "describe.skip",
                r"\b(?:describe|context|suite|it|test|specify)\.(?:skip|todo|failing)\b",
            ),
            ("describe.skipIf", r"\b(?:describe|it|test)\.(?:skipIf|runIf)\b"),
            ("xit", r"\b(?:xit|xdescribe|xtest|xspecify)[ \t]*\("),
        ),
    ),
    (
        ".go",
        (
            ("t.Skip", r"\bt\.Skip(?:f|Now)?\("),
            ("testing.Short", r"\btesting\.Short\(\)"),
        ),
    ),
    (".java .kt .kts .scala", (("@Disabled", r"@(?:Disabled|Ignore)\b"),)),
    (".cs", (("[Ignore]", r"\[[ \t]*Ignore\b"),)),
    (
        ".rb",
        (
            ("xit/pending", r"^[ \t]*(?:xit|pending|skip)\b"),
            ("skip: true", r"\bskip:[ \t]*true\b"),
        ),
    ),
    (".rs", (("#[ignore]", r"#\[[ \t]*ignore\b"),)),
    (".php", (("markTestSkipped", r"\bmarkTest(?:Skipped|Incomplete)\("),)),
)


SKIP_MARKERS_BY_EXTENSION = {
    extension: tuple((name, re.compile(pattern, re.M)) for name, pattern in markers)
    for extensions, markers in SKIP_MARKER_GROUPS
    for extension in extensions.split()
}


# A line that builds a skip on purpose (a fixture, a test of this check) says so.
SKIP_MARKER_ESCAPE = "skipped-cover-ok"


# Headings match by meaning; anything else goes in `headings.*` in config.json.
TEST_PLAN_HEADING_PATTERN = re.compile(
    r"^#{2,4}\s+(?:Test Plan|Tests|Test Cases|Test Design|Testing|Test Strategy)\b",
    re.M | re.I,
)


# The NFR exemption heading ("NFRs Validated Outside Code" and rewordings).
OUTSIDE_CODE_HEADING_PATTERN = re.compile(
    r"\boutside\b[^#]{0,32}\bcode\b|\bnot\b[^#]{0,32}\bin\s+code\b"
    r"|\bvalidated\b[^#]{0,32}\b(?:infra|infrastructure|externally|process)\b",
    re.I,
)


# The functional (REQ-*) exemption heading: a bigger claim than an NFR
# exemption, so it is separate. It must stay disjoint from the NFR pattern
# (pinned by a test), or an NFR listed under it silently stops being tracked.
FUNCTIONAL_OUTSIDE_CODE_HEADING_PATTERN = re.compile(
    r"\bno\b[^#]{0,24}\bin-?code\b[^#]{0,24}\bverif"
    r"|\bwithout\b[^#]{0,24}\b(?:no\s+)?in-?code\b[^#]{0,24}\bverif"
    r"|\bwithout\b[^#]{0,32}\bverif",
    re.I,
)


# A fence opens with 3+ backticks or tildes and closes on the same character.
CODE_FENCE_PATTERN = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*(\S*)")


# EARS keywords are uppercase, so these match case-SENSITIVELY: the English
# words "as" and "unless" inside a canonical requirement are not keywords.
SHALL_PATTERN = re.compile(r"\bSHALL\b")


LOWERCASE_SHALL_PATTERN = re.compile(r"\bshall\b")


LOWERCASE_EARS_KEYWORD_PATTERN = re.compile(r"^(when|while|where|if)\b")


DEPRECATED_EARS_PATTERNS = [
    (
        re.compile(r"\bALWAYS\s+SHALL\b"),
        "ALWAYS SHALL -> ubiquitous (drop ALWAYS): 'The <system> SHALL ...'",
    ),
    (
        re.compile(r"\bUNLESS\b"),
        "UNLESS -> 'IF NOT ..., THEN ... SHALL ...' (or WHERE)",
    ),
]


# A predicate, not a regex: `WHERE <feature>, IF <cond>, THEN ...` is canonical.
DEPRECATED_LEADING_THEN_HINTS = [
    ("WHERE", "WHERE ... THEN (state-driven) -> 'WHILE ..., the <system> SHALL ...'"),
    ("AS", "AS ... THEN -> 'IF ..., THEN ... SHALL ...'"),
]


# A quoted span is copy the system emits, not requirement vocabulary. Blanked
# to a space so word boundaries survive.
# A single quote opens or closes a span only away from a word: `spec's` does not.
QUOTED_SPAN_PATTERN = re.compile(
    "`[^`]*`|\"[^\"]*\"|(?<![\\w'])'[^']*'(?![\\w])|“[^”]*”"
)


EARS_LEADING_KEYWORDS = frozenset(("WHEN", "WHILE", "WHERE", "IF", "THEN"))


NON_EARS_KEYWORD_HINTS = {
    "AFTER": "WHEN",
    "BEFORE": "WHILE ... has not yet",
    "ONCE": "WHEN",
    "UNTIL": "WHILE",
    "GIVEN": "WHERE or WHILE",
    "DURING": "WHILE",
    "WHENEVER": "WHEN",
    "UPON": "WHEN",
    "ASSUMING": "WHERE",
    "PROVIDED": "WHERE",
}


FIRST_WORD_PATTERN = re.compile(r"^\s*([A-Z][A-Z0-9-]{1,})\b")


# The main clause needs a subject between the trigger and SHALL.
EARS_MAIN_CLAUSE_PATTERN = re.compile(r"(?:^|,)\s*(?:THEN\s+)?(\S.*?)\bSHALL\b")


# Unverifiable words: a requirement using one cannot be tested.
VAGUE_TERMS = frozenset(
    "fast slow quick quickly responsive user-friendly easy intuitive simple robust"
    " scalable efficient reliable performant seamless appropriate reasonable"
    " adequate sufficient optimal flexible lightweight".split()
)


VAGUE_TERM_PATTERN = re.compile(r"\b(%s)\b" % "|".join(sorted(VAGUE_TERMS)), re.I)


# Retired only when the requirement text begins with REMOVED; one that merely
# mentions a removed thing stays active.
REMOVED_MARKER_PATTERN = re.compile(r"^[`*_\s]*REMOVED\b")


# Legacy artifacts are recognised by exact file name, never directory name; the
# ambiguous `architecture.md` counts only when its text names the scheme.
UNAMBIGUOUS_LEGACY_STEERING_NAMES = {"product.md", "tech.md", "test-strategy.md"}


CORROBORATED_LEGACY_STEERING_NAMES = {"architecture.md"}


LEGACY_SCHEME_REFERENCE_PATTERN = re.compile(
    r"\.sdlc/|\bADR-\d|\bRULE-\d|\bUS-\d|\bAC-\d|\bNFR-\d|\bFeature Key\b"
)


LEGACY_REQUIREMENT_NAMES = {"problem-brief.md", "entity-dictionary.md"}


LEGACY_SPEC_NAMES = {"spec.md", "requirements.md", "design.md"}

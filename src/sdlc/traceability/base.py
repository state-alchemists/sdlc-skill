"""Paths, extensions, roles, comment syntax, findings, and file reading."""

# SPEC: .sdlc/specs/validator/spec.md
# IMPLEMENTS: FIX:REQ-001, FIX:REQ-002, FIX:REQ-003

from __future__ import annotations

import collections
import json
import os
import re

ERROR, WARNING, INFO = "ERROR", "WARNING", "INFO"

EXIT_CLEAN, EXIT_WARNINGS, EXIT_ERRORS = 0, 1, 2

TraceabilityTag = collections.namedtuple(
    "TraceabilityTag", "feature_key requirement_id kind relative_path role"
)

SKIPPED_DIRECTORIES = set(
    ".git .sdlc node_modules vendor third_party dist build __pycache__ .venv venv"
    " .mypy_cache .pytest_cache .ruff_cache target .next .nuxt .svelte-kit .turbo"
    " coverage htmlcov .tox .terraform .gradle .cache .idea .vscode Pods"
    " DerivedData .zrb .worktrees".split()
)

SKIPPED_EXTENSIONS = set(
    ".png .jpg .jpeg .gif .pdf .zip .gz .tar .lock .ico .woff .woff2 .ttf .eot"
    " .mp4 .mp3 .bin .so .dll .dylib .class .jar .wasm .pyc"
    " .vrma .glb .gltf .webm .wav".split()
)

# `pip install .` leaves these in the tree; a build artifact is never the project's source.
DEFAULT_GENERATED_GLOBS = ["*.egg-info/*", "*.dist-info/*"]

MAX_SCANNED_BYTES = 2 * 1024 * 1024

# Never scanned. Documentation shows the tag format rather than claiming it;
# prose and data implement nothing. `.jsonc`/`.json5` carry real comments, so
# they stay scannable.
DOCUMENTATION_EXTENSIONS = set(".md .markdown .rst .adoc .asciidoc .org".split())

UNTAGGABLE_EXTENSIONS = set(
    ".txt .text .log .csv .tsv .json .jsonl .ndjson .geojson".split()
)

UNSCANNED_EXTENSIONS = DOCUMENTATION_EXTENSIONS | UNTAGGABLE_EXTENSIONS

# Every scanned file is SOURCE or TEST; DOC files are skipped before reading.
ROLE_SOURCE, ROLE_TEST, ROLE_DOC = "source", "test", "doc"

EXPECTED_ROLE_BY_KIND = {"IMPLEMENTS": ROLE_SOURCE, "COVERS": ROLE_TEST}

# Matched on path COMPONENTS and filename STEMS, never substrings, so
# `src/contest/` stays source. `features` is deliberately absent: `src/features/`
# is a component directory more often than a Cucumber suite.
DEFAULT_TEST_DIRECTORY_NAMES = (
    "tests test tests-js spec specs __tests__ testing e2e cypress"
    " integration-tests integration_tests".split()
)

DEFAULT_TEST_STEM_PATTERNS = (
    "test_* *_test *_tests *_spec *.test *.spec *Test *Tests *Spec *Specs"
    " conftest *.cy *.e2e *_e2e *IT *ITCase *TestCase *.tftest".split()
)

DEFAULT_TEST_PATH_FRAGMENTS = (
    "src/test/ src/it/ src/androidTest/ src/integrationTest/"
    " src/functionalTest/".split()
)

# A tag counts only inside a real comment. An extension may carry several
# leaders (`.m` is Objective-C and MATLAB): accepting both loses fewer tags.
LINE_COMMENT_EXTENSIONS_BY_LEADER = {
    "#": ".py .rb .sh .bash .zsh .fish .pl .pm .r .yaml .yml .toml .tf .tfvars"
    " .ex .exs .jl .nim .cr .conf .cmake .mk .pp .rake .tcl .awk .ps1 .gemspec"
    " .dockerfile",
    "//": ".js .jsx .mjs .cjs .ts .tsx .go .rs .java .c .h .cpp .hpp .cc .hh .cs"
    " .swift .kt .kts .scala .dart .php .proto .gradle .groovy .sol .zig .m .mm"
    " .scss .less .jsonc .json5 .v .sv .glsl .hlsl .vue .svelte .astro",
    "--": ".sql .hs .lhs .lua .elm .adb .ads .vhd .vhdl .applescript",
    ";": ".lisp .cl .clj .cljs .cljc .el .scm .rkt .ini .asm .s",
    "%": ".tex .sty .erl .hrl .prolog",
    "!": ".f .f90 .f95 .f03 .f08",
    "'": ".vb .vbs .bas",
    '"': ".vim .vimrc",
    "REM ": ".bat .cmd",
}

BLOCK_COMMENT_EXTENSIONS_BY_PAIR = {
    ("/*", "*/"): ".js .jsx .mjs .cjs .ts .tsx .go .rs .java .c .h .cpp .hpp .cc"
    " .hh .cs .swift .kt .kts .scala .dart .php .css .scss .less .proto .sol"
    " .groovy .gradle .m .mm .v .sv .glsl .hlsl .vue .svelte .astro",
    ("<!--", "-->"): ".html .htm .xhtml .xml .xsl .xslt .svg .vue .svelte .astro"
    " .plist .resx",
    ("=begin", "=end"): ".rb",
    ("{-", "-}"): ".hs .lhs .elm",
    ("--[[", "]]"): ".lua",
}

# For an extension in neither table: broad, so an unlisted language keeps its
# tags. Prose still fails, carrying no leader.
FALLBACK_LINE_COMMENT_LEADERS = ("#", "//", "--", ";", "%", "!")

# Continuation markers a comment body may open with (javadoc `*`, doubled
# leaders, box-drawing dashes), stripped before the tag is matched.
COMMENT_CONTINUATION_PATTERN = re.compile(r"^[\s*#/\-!;%]*")


def get_inverted_extension_table(extensions_by_marker):
    """Invert {marker: "ext ext ..."} into {ext: [marker, ...]}."""
    markers_by_extension = {}
    for marker, extensions in extensions_by_marker.items():
        for extension in extensions.split():
            markers_by_extension.setdefault(extension, []).append(marker)
    return markers_by_extension


LINE_COMMENT_LEADERS_BY_EXTENSION = get_inverted_extension_table(
    LINE_COMMENT_EXTENSIONS_BY_LEADER
)


BLOCK_COMMENT_PAIRS_BY_EXTENSION = get_inverted_extension_table(
    BLOCK_COMMENT_EXTENSIONS_BY_PAIR
)


CONFIG_RELATIVE_PATH = os.path.join(".sdlc", "config.json")


# Where the steering documents live. `.sdlc/docs` is the historical default, so
# a project that declares nothing keeps the path it already has.
DEFAULT_DOCS_ROOT = os.path.join(".sdlc", "docs")


DOCS_ROOT_NAME = "layout.docs_root"


CONFIG_LIST_FIELDS = {
    "layout": (
        "test_directory_names",
        "test_stem_patterns",
        "test_path_fragments",
        "source_overrides",
        "test_overrides",
        "generated_globs",
        "vendored_globs",
    ),
    "headings": ("test_plan", "outside_code", "outside_code_functional"),
    "scan": ("skip_directories", "scan_directories"),
}


def read_file_text(path, maximum_bytes=None, relative_path=None, report=None):
    """Return a file's text, or None when it is missing, binary, or oversized.

    A scanner passes `report` so a skip is announced rather than looking like a
    file with no tags.
    """
    maximum_bytes = MAX_SCANNED_BYTES if maximum_bytes is None else maximum_bytes
    try:
        file_size = os.path.getsize(path)
        if file_size > maximum_bytes:
            if report is not None:
                report.add_warning(
                    "skipped-file",
                    "%s was not scanned for tags (%.1f MB exceeds the "
                    "%.1f MB scan limit). Raise scan.max_file_bytes in "
                    "%s, or exclude the path."
                    % (
                        relative_path,
                        file_size / 1048576.0,
                        maximum_bytes / 1048576.0,
                        CONFIG_RELATIVE_PATH,
                    ),
                    relative_path,
                    "raise scan.max_file_bytes in %s, or exclude the path with "
                    "`sdlc validate --exclude <glob>`" % CONFIG_RELATIVE_PATH,
                )
            return None
        with open(path, "rb") as file_handle:
            raw_bytes = file_handle.read()
        if b"\x00" in raw_bytes:
            if report is not None:
                report.add_info(
                    "skipped-file",
                    "%s was not scanned for tags (binary content)." % relative_path,
                    relative_path,
                )
            return None
        return raw_bytes.decode("utf-8", errors="replace")
    except (OSError, ValueError):
        if report is not None:
            report.add_warning(
                "skipped-file",
                "%s could not be read." % relative_path,
                relative_path,
                "check the file's permissions and encoding, or exclude it with "
                "`sdlc validate --exclude <glob>`",
            )
        return None


FINDING_FIELDS = ("severity", "check", "message", "location")


class Finding(tuple):
    """`(severity, check, message, location)` that also carries its `fix` text."""

    def __new__(cls, severity, check, message, location="", fix=""):
        finding = super().__new__(cls, (severity, check, message, location))
        finding.fix = fix
        return finding


class Report:
    """Collects findings, each a `Finding`: a 4-tuple that also holds its `fix`."""

    def __init__(self):
        self.findings = []
        self.specs = []

    def add_error(self, check, message, location="", fix=""):
        self.findings.append(Finding(ERROR, check, message, location, fix))

    def add_warning(self, check, message, location="", fix=""):
        self.findings.append(Finding(WARNING, check, message, location, fix))

    def add_info(self, check, message, location="", fix=""):
        self.findings.append(Finding(INFO, check, message, location, fix))

    def count_by_severity(self):
        """Return (error_count, warning_count, info_count)."""
        severities = [finding[0] for finding in self.findings]
        return tuple(severities.count(s) for s in (ERROR, WARNING, INFO))


def emit_text_report(report, verbose=False):
    """Print findings most-severe first, grouping repeated INFO unless verbose."""
    severity_order = {ERROR: 0, WARNING: 1, INFO: 2}
    sorted_findings = sorted(
        report.findings, key=lambda finding: severity_order[finding[0]]
    )
    info_groups = {}
    for finding in sorted_findings:
        if finding[0] == INFO:
            info_groups.setdefault(finding[1], []).append(finding)
            continue
        _print_finding(finding)
    for check, items in info_groups.items():
        if verbose or len(items) == 1:
            for item in items:
                _print_finding(item)
        else:
            print(
                "INFO: %s — %d findings; run with --verbose or --json for detail."
                % (check, len(items))
            )
    error_count, warning_count, info_count = report.count_by_severity()
    print(
        "\n%d errors, %d warnings, %d info" % (error_count, warning_count, info_count)
    )


def emit_json_report(report):
    """Print the same findings as JSON, for CI and other tools."""
    error_count, warning_count, info_count = report.count_by_severity()
    print(
        json.dumps(
            {
                "summary": {
                    "errors": error_count,
                    "warnings": warning_count,
                    "info": info_count,
                },
                "specs": report.specs,
                "findings": [
                    dict(zip(FINDING_FIELDS, finding), fix=finding.fix)
                    for finding in report.findings
                ],
            },
            indent=2,
        )
    )


def _print_finding(finding):
    """Print one finding, then its fix on the next line when it has one."""
    severity, check, message, location = finding
    suffix = " (%s)" % location if location else ""
    print("%s: %s — %s%s" % (severity, check, message, suffix))
    if finding.fix:
        print("  fix: %s" % finding.fix)

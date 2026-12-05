"""Shared fixtures for the split traceability regression cases."""

# SPEC: .sdlc/specs/validator/spec.md

from __future__ import annotations

import functools
import json
import os
import shutil
import sys
import tempfile

REPOSITORY_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
sys.path.insert(0, os.path.join(REPOSITORY_ROOT, "src"))

DEFAULT_FEATURE_KEY = "USERMGMT"


def get_spec_header(feature_key):
    """Return the spec preamble, or just a title when the key is omitted."""
    title = "# Feature Spec: User Management\n\n"
    return (
        title
        if feature_key is None
        else ("%s**Feature Key:** %s\n\n" % (title, feature_key))
    )


# --------------------------------------------------------------------------
# Fixture helpers
# --------------------------------------------------------------------------
def get_ears_findings(requirement):
    """Return the findings for a project whose single requirement is `requirement`."""
    return get_findings(
        requirements=["- `REQ-001` (AC-001): %s" % requirement],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )


def get_spec_text_findings(
    spec_text, source=None, test=None, config=None, extra_files=None
):
    """Return the findings for a project whose spec.md is written out verbatim."""
    root = tempfile.mkdtemp()
    try:
        write_file(
            root, os.path.join(".sdlc", "specs", "user-mgmt", "spec.md"), spec_text
        )
        if config is not None:
            write_file(root, os.path.join(".sdlc", "config.json"), json.dumps(config))
        write_file(
            root,
            os.path.join("src", "users.py"),
            source or "# IMPLEMENTS: USERMGMT:REQ-001\n",
        )
        write_file(
            root,
            os.path.join("tests", "test_users.py"),
            test or "# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        )
        for relative_path, content in sorted((extra_files or {}).items()):
            write_file(root, relative_path, content)
        return run_validator(root)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def get_findings(
    requirements,
    source,
    test,
    nfr_rows=None,
    test_plan_rows=("| UT-001 | REQ-001 |",),
    legacy_test_plan=None,
    outside_code_nfrs=None,
    problem_brief=None,
    only_feature=None,
    extra_files=None,
    config=None,
    source_path=None,
    test_path=None,
    relax_tag_roles=False,
):
    """Build a one-feature project in a temp dir and return the validator findings.

    `source_path`/`test_path` place the tagged files somewhere other than the
    default `src/users.py` and `tests/test_users.py`, which is how the file-role
    classification is exercised across real-world layouts.
    """
    root = tempfile.mkdtemp()
    try:
        write_spec(
            root,
            "user-mgmt",
            requirements,
            nfr_rows,
            test_plan_rows,
            outside_code_nfrs=outside_code_nfrs,
        )
        if problem_brief:
            write_file(
                root,
                os.path.join(".sdlc", "requirements", "problem-brief.md"),
                problem_brief,
            )
        if legacy_test_plan:
            write_file(
                root,
                os.path.join(".sdlc", "tests", "user-mgmt", "test-plan.md"),
                legacy_test_plan,
            )
        if config is not None:
            write_file(
                root,
                os.path.join(".sdlc", "config.json"),
                config if isinstance(config, str) else json.dumps(config),
            )
        if source is not None:
            write_file(
                root,
                source_path or os.path.join("src", "users.py"),
                source + "def signup(): pass\n",
            )
        if test is not None:
            write_file(
                root,
                test_path or os.path.join("tests", "test_users.py"),
                test + "def test_signup(): pass\n",
            )
        for relative_path, content in sorted((extra_files or {}).items()):
            write_file(root, relative_path, content)
        return run_validator(
            root, only_feature=only_feature, relax_tag_roles=relax_tag_roles
        )
    finally:
        shutil.rmtree(root, ignore_errors=True)


def write_spec(
    root,
    slug,
    requirements,
    nfr_rows,
    test_plan_rows,
    outside_code_nfrs=None,
    feature_key=DEFAULT_FEATURE_KEY,
):
    """Write a spec.md for one feature, with optional NFR table and test plan."""
    sections = [
        get_spec_header(feature_key),
        "## Requirements\n\n",
        "\n".join(requirements),
        "\n\n",
    ]
    if nfr_rows:
        sections += [
            "## Non-Functional Requirements\n\n",
            "| ID | Requirement | Target | Validated By |\n",
            "|----|-------------|--------|--------------|\n",
            "\n".join(nfr_rows),
            "\n\n",
        ]
    if outside_code_nfrs:
        sections += [
            "## NFRs Validated Outside Code\n\n",
            "\n".join(outside_code_nfrs),
            "\n\n",
        ]
    if test_plan_rows:
        sections += [
            "## Test Plan\n\n### Unit Tests\n",
            "| ID | Req |\n|----|-----|\n",
            "\n".join(test_plan_rows),
            "\n",
        ]
    write_file(root, os.path.join(".sdlc", "specs", slug, "spec.md"), "".join(sections))


def write_file(root, relative_path, content):
    """Write one file, creating its parent directories."""
    path = os.path.join(root, relative_path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as file_handle:
        file_handle.write(content)


def run_validator(root, only_feature=None, excluded_patterns=(), relax_tag_roles=False):
    """Validate the project at `root` and return its findings."""
    return (
        load_validator()
        .validate_project(
            root,
            only_feature=only_feature,
            excluded_patterns=excluded_patterns,
            relax_tag_roles=relax_tag_roles,
        )
        .findings
    )


def get_matching_findings(findings, severity=None, check=None, message=None):
    """Return the findings matching every filter given."""
    return [
        finding
        for finding in findings
        if (severity is None or finding[0] == severity)
        and (check is None or finding[1] == check)
        and (message is None or message in finding[2])
    ]


def has_finding(findings, check=None, message=None):
    """Return True when a finding matches the check name and message fragment."""
    return bool(get_matching_findings(findings, check=check, message=message))


def has_severity(findings, severity, check=None):
    """Return True when a finding of this severity (and optionally check) exists."""
    return bool(get_matching_findings(findings, severity=severity, check=check))


def get_finding_message(findings, check=None):
    """Return the first message for a check, or None when there is no finding."""
    matches = get_matching_findings(findings, check=check)
    return matches[0][2] if matches else None


def load_validator():
    """Import the traceability package once; every case shares it."""
    import sdlc.traceability as module

    return module

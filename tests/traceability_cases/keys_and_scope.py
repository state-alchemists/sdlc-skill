"""Cases for Feature Keys, duplicate IDs, EARS casing, and feature-scoped runs."""

# SPEC: .sdlc/specs/validator/spec.md

import os
import tempfile

from traceability_cases.helpers import (
    get_findings,
    has_finding,
    run_validator,
    write_file,
    write_spec,
)


def case_unkeyed_tag_warns():
    """A pre-Feature-Key tag is tolerated, with a nudge to re-key it.

    Also under --feature: an unkeyed tag belongs to no feature, so scoping must
    not swallow the one warning that explains an otherwise untraced requirement.
    """
    for only_feature in (None, "user-mgmt"):
        findings = get_findings(
            requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
            source="# IMPLEMENTS: USERMGMT:REQ-001\n# @sdlc REQ-001\n",
            test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
            only_feature=only_feature,
        )
        assert has_finding(findings, check="unkeyed-tag"), (
            "an unkeyed tag was accepted without a warning (--feature %s)"
            % only_feature
        )


def case_duplicate_feature_key_errors():
    """Two features may not share a Feature Key — ids would collide."""
    with tempfile.TemporaryDirectory() as root:
        for slug in ("user-mgmt", "billing"):
            write_spec(
                root,
                slug,
                ["- `REQ-001` (AC-001): The system SHALL work."],
                nfr_rows=None,
                test_plan_rows=["| UT-001 | REQ-001 |"],
            )
        findings = run_validator(root)
    assert has_finding(
        findings, check="key-unique"
    ), "two specs sharing a Feature Key were accepted"


def case_removed_requirement_keeping_its_citation_is_retired():
    """`REQ-002 (AC-002): REMOVED ...` is the form the spec template produces."""
    findings = get_findings(
        requirements=[
            "- `REQ-001` (AC-001): The system SHALL sign up users.",
            "- `REQ-002` (AC-002): REMOVED (2026-01-01) — superseded by REQ-001.",
        ],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert not has_finding(
        findings, check="trace-code", message="REQ-002"
    ), "a retired requirement that kept its AC citation was still required in code"
    assert not has_finding(
        findings, check="ears", message="REQ-002"
    ), "a retired requirement was checked for EARS syntax"


def case_nfr_row_wording_alone_does_not_exempt():
    """Words in the Validated By cell exempt nothing — only the heading does."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        nfr_rows=[
            "| NFR-001 | Latency | p95 < 300ms | load test in the checkout process |"
        ],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert has_finding(
        findings, check="trace-code", message="NFR-001"
    ), "an NFR was exempted by the word 'process' in its Validated By cell"


def case_lowercase_shall_is_flagged():
    """Uppercase is what makes a keyword a keyword."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): the system shall sign up users."],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert has_finding(
        findings, check="ears", message="REQ-001"
    ), "a lowercase 'shall' passed as canonical EARS"


def case_lowercase_ears_keyword_is_flagged():
    """A lowercase leading keyword is prose, not an event-driven requirement."""
    findings = get_findings(
        requirements=[
            "- `REQ-001` (AC-001): when a user signs up, the system SHALL email them."
        ],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert has_finding(
        findings, check="ears", message="REQ-001"
    ), "a lowercase EARS keyword passed as canonical"


def case_feature_scope_leaves_other_features_alone():
    """--feature narrows findings; it must not dangle every other feature's tags."""
    with tempfile.TemporaryDirectory() as root:
        write_spec(
            root,
            "user-mgmt",
            ["- `REQ-001` (AC-001): The system SHALL sign up users."],
            nfr_rows=None,
            test_plan_rows=["| UT-001 | REQ-001 |"],
        )
        write_spec(
            root,
            "billing",
            ["- `REQ-001` (AC-002): The system SHALL charge cards."],
            nfr_rows=None,
            test_plan_rows=["| UT-001 | REQ-001 |"],
            feature_key="BILLING",
        )
        write_file(
            root, os.path.join("src", "users.py"), "# IMPLEMENTS: USERMGMT:REQ-001\n"
        )
        write_file(
            root,
            os.path.join("tests", "test_users.py"),
            "# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        )
        write_file(
            root, os.path.join("src", "billing.py"), "# IMPLEMENTS: BILLING:REQ-001\n"
        )
        write_file(
            root,
            os.path.join("tests", "test_billing.py"),
            "# COVERS: BILLING:REQ-001, BILLING:UT-001\n",
        )
        findings = run_validator(root, only_feature="user-mgmt")
    assert not has_finding(
        findings, check="dangling-tag"
    ), "--feature reported another feature's tags as dangling"
    assert not has_finding(
        findings, check="trace-code"
    ), "--feature reported coverage errors outside the selected feature"


def case_slug_that_cannot_make_a_key_errors():
    """`2fa` -> `2FA` is not a valid key: tags could never resolve, so say so."""
    with tempfile.TemporaryDirectory() as root:
        write_spec(
            root,
            "2fa",
            ["- `REQ-001` (AC-001): The system SHALL verify codes."],
            nfr_rows=None,
            test_plan_rows=["| UT-001 | REQ-001 |"],
            feature_key=None,
        )
        findings = run_validator(root)
    assert has_finding(
        findings, check="feature-key", message="2FA"
    ), "a slug that cannot produce a valid Feature Key was accepted silently"


def case_markdown_examples_are_not_tags():
    """A fenced example in a README documents the format; it claims nothing."""
    with tempfile.TemporaryDirectory() as root:
        write_spec(
            root,
            "user-mgmt",
            ["- `REQ-001` (AC-001): The system SHALL sign up users."],
            nfr_rows=None,
            test_plan_rows=["| UT-001 | REQ-001 |"],
        )
        write_file(
            root, os.path.join("src", "users.py"), "# IMPLEMENTS: USERMGMT:REQ-001\n"
        )
        write_file(
            root,
            os.path.join("tests", "test_users.py"),
            "# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        )
        write_file(
            root,
            "README.md",
            "Tag source files like this:\n\n"
            "```python\n# IMPLEMENTS: AUTH:REQ-042\n```\n",
        )
        findings = run_validator(root)
    assert not has_finding(
        findings, check="dangling-tag"
    ), "an example inside a fenced code block was read as a real tag"


def case_excluded_file_is_not_scanned():
    """--exclude covers the examples that live outside a code fence."""
    with tempfile.TemporaryDirectory() as root:
        write_spec(
            root,
            "user-mgmt",
            ["- `REQ-001` (AC-001): The system SHALL sign up users."],
            nfr_rows=None,
            test_plan_rows=["| UT-001 | REQ-001 |"],
        )
        write_file(
            root, os.path.join("src", "users.py"), "# IMPLEMENTS: USERMGMT:REQ-001\n"
        )
        write_file(
            root,
            os.path.join("tests", "test_users.py"),
            "# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        )
        write_file(root, "AGENTS.md", "Tag files like IMPLEMENTS: AUTH:REQ-042\n")
        findings = run_validator(root, excluded_patterns=["AGENTS.md"])
    assert not has_finding(
        findings, check="dangling-tag"
    ), "an excluded file was still scanned for tags"

"""Cases for file-role classification and comment-aware tag parsing."""

# SPEC: .sdlc/specs/validator/spec.md

import os

from traceability_cases.helpers import (
    get_findings,
    has_finding,
)


def case_a_file_cannot_implement_and_cover_itself():
    """The headline defect: one source file, both headers, and no tests at all
    used to validate clean and exit 0."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        test=None,
    )
    assert has_finding(
        findings, check="trace-test", message="USERMGMT:REQ-001"
    ), "a source file covering itself still satisfied test coverage"
    assert has_finding(
        findings, check="tag-role", message="COVERS"
    ), "a COVERS: tag in a source file was not reported"


def case_covers_in_a_source_file_names_where_the_tag_actually_is():
    """The coverage error cross-references the misplaced tag, so the two
    findings read as one story instead of two unrelated failures."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        test=None,
    )
    assert has_finding(
        findings, check="trace-test", message="src/users.py"
    ), "the coverage error did not name the file holding the misplaced tag"


def case_implements_in_a_test_file_does_not_satisfy_code_coverage():
    """Roles inverted: IMPLEMENTS in tests/, COVERS in src/, used to be clean."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        test="# IMPLEMENTS: USERMGMT:REQ-001\n",
    )
    assert has_finding(
        findings, check="trace-code", message="USERMGMT:REQ-001"
    ), "an IMPLEMENTS: header in a test file still satisfied code coverage"
    assert has_finding(
        findings, check="tag-role", message="IMPLEMENTS"
    ), "an IMPLEMENTS: tag in a test file was not reported"


def case_colocated_go_test_is_classified_as_a_test():
    """Go puts `auth_test.go` beside `auth.go` with no tests/ directory."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="// IMPLEMENTS: USERMGMT:REQ-001\n",
        test="// COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        source_path=os.path.join("internal", "auth", "auth.go"),
        test_path=os.path.join("internal", "auth", "auth_test.go"),
    )
    assert not has_finding(
        findings, check="trace-code"
    ), "a Go source file outside src/ was not recognised as source"
    assert not has_finding(
        findings, check="trace-test"
    ), "a colocated Go _test.go file was not recognised as a test"
    assert not has_finding(
        findings, check="tag-role"
    ), "a correct Go layout produced a tag-role finding"


def case_maven_layout_is_classified_correctly():
    """src/test/java is a test tree even though it sits under src/."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="// IMPLEMENTS: USERMGMT:REQ-001\n",
        test="// COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        source_path=os.path.join("src", "main", "java", "Users.java"),
        test_path=os.path.join("src", "test", "java", "UsersTest.java"),
    )
    assert not has_finding(
        findings, check="trace-code"
    ), "src/main/java was not recognised as source"
    assert not has_finding(
        findings, check="trace-test"
    ), "src/test/java was not recognised as a test tree"


def case_tag_in_a_string_literal_is_not_a_tag():
    """`MSG = "IMPLEMENTS: ..."` is data, not a traceability claim."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source='MSG = "IMPLEMENTS: USERMGMT:REQ-001"\n',
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert has_finding(
        findings, check="trace-code", message="USERMGMT:REQ-001"
    ), "a tag inside a string literal still satisfied code coverage"


def case_negated_mention_of_implements_is_not_a_tag():
    """A comment ABOUT the format is not a claim. The tag must open its comment."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="# This file does NOT IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert has_finding(
        findings, check="trace-code", message="USERMGMT:REQ-001"
    ), "prose mentioning IMPLEMENTS: mid-sentence still claimed coverage"


def case_tag_in_a_plain_text_file_is_not_a_tag():
    """notes.txt is not code. It used to satisfy both checks on its own."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source=None,
        test=None,
        extra_files={
            "notes.txt": "IMPLEMENTS: USERMGMT:REQ-001\n"
            "COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n"
        },
    )
    assert has_finding(
        findings, check="trace-code", message="USERMGMT:REQ-001"
    ), "a plain text file satisfied code coverage"
    assert has_finding(
        findings, check="trace-test", message="USERMGMT:REQ-001"
    ), "a plain text file satisfied test coverage"


def case_unfenced_documentation_prose_is_not_a_tag():
    """Documentation shows the format; it never claims coverage, fenced or not."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        extra_files={"README.md": "Write IMPLEMENTS: AUTH:REQ-042 at the top.\n"},
    )
    assert not has_finding(
        findings, check="dangling-tag"
    ), "un-fenced prose in a README was read as a real tag"


def case_tag_in_a_block_comment_is_a_tag():
    """The true-positive guard: /* */ and <!-- --> are real comments."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="/*\n * IMPLEMENTS: USERMGMT:REQ-001\n */\n",
        test="// COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        source_path=os.path.join("src", "users.ts"),
        test_path=os.path.join("src", "users.test.ts"),
    )
    assert not has_finding(
        findings, check="trace-code"
    ), "a tag inside a /* */ block comment was not counted"
    assert not has_finding(
        findings, check="trace-test"
    ), "a // tag in a colocated .test.ts file was not counted"

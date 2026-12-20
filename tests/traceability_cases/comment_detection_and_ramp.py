"""Cases for comment detection, role defaults, and the migration ramp."""

# SPEC: .sdlc/specs/validator/spec.md

import os
import tempfile

from traceability_cases.helpers import (
    get_findings,
    has_finding,
    has_severity,
    run_validator,
    write_file,
    write_spec,
)


def case_ordinary_docs_architecture_is_not_legacy():
    """MkDocs, Docusaurus and Diataxis all emit docs/architecture.md. Treating it
    as a marker made /sdlc-init refuse to write steering docs on virgin projects."""
    with tempfile.TemporaryDirectory() as root:
        write_spec(
            root,
            "user-mgmt",
            ["- `REQ-001` (AC-001): The system SHALL sign up users."],
            nfr_rows=None,
            test_plan_rows=["| UT-001 | REQ-001 |"],
        )
        write_file(root, "mkdocs.yml", "site_name: Our Project\n")
        write_file(root, os.path.join("docs", "index.md"), "# Welcome\n")
        write_file(
            root,
            os.path.join("docs", "architecture.md"),
            "# How our system is put together\n\nWe use a queue.\n",
        )
        findings = run_validator(root)
    assert not has_finding(
        findings, check="legacy-layout"
    ), "an ordinary project's docs/architecture.md was reported as a legacy layout"


def case_docs_architecture_citing_the_scheme_is_legacy():
    """The true-positive guard: a weak name counts when its text corroborates it."""
    with tempfile.TemporaryDirectory() as root:
        write_spec(
            root,
            "user-mgmt",
            ["- `REQ-001` (AC-001): The system SHALL sign up users."],
            nfr_rows=None,
            test_plan_rows=["| UT-001 | REQ-001 |"],
        )
        write_file(
            root,
            os.path.join("docs", "architecture.md"),
            "# Architecture\n\nKey decisions: see ADR-0007 for the database.\n",
        )
        findings = run_validator(root)
    assert has_finding(
        findings, check="legacy-layout", message="steering docs"
    ), "a legacy architecture.md that cites an ADR was not detected"


def case_apostrophe_inside_a_string_does_not_hide_the_comment():
    """`msg := "it's here" // IMPLEMENTS: ...` — counting each quote character
    separately made the line look like an open string, so the header vanished
    while sitting in plain sight and its requirement reported as unimplemented."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source='package auth\nvar msg = "it\'s here" // IMPLEMENTS: USERMGMT:REQ-001\n',
        source_path=os.path.join("internal", "auth", "session.go"),
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert not has_finding(
        findings, check="trace-code"
    ), "an apostrophe inside a string hid the IMPLEMENTS header after it"


def case_unpaired_quote_does_not_hide_the_comment():
    """A quote with no partner on the line opens nothing: Rust's `&'a str` and
    Lisp's `'(a b)` would otherwise swallow every comment after them."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="fn signup<'a>(name: &str) {} // IMPLEMENTS: USERMGMT:REQ-001\n",
        source_path=os.path.join("src", "signup.rs"),
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert not has_finding(
        findings, check="trace-code"
    ), "a Rust lifetime was read as an open string, hiding the header"


def case_browser_suite_is_classified_as_a_test():
    """A Cypress or Playwright suite is a test suite. `cypress/e2e/*.cy.ts`
    matched no default, so the role rule failed a project on files that were
    tests all along."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="// IMPLEMENTS: USERMGMT:REQ-001\n",
        source_path=os.path.join("app", "signup.ts"),
        test="// COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        test_path=os.path.join("cypress", "e2e", "signup.cy.ts"),
    )
    assert not has_finding(
        findings, check="tag-role"
    ), "a Cypress spec was classified as a source file"
    assert not has_finding(
        findings, check="trace-test"
    ), "a browser test did not satisfy test coverage"


def case_header_inside_a_python_docstring_does_not_count():
    """A docstring is a string, not a comment. ANNOTATION.md puts the `#` header
    after it; this pins the behaviour so guidance and parser agree."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source='"""Signup.\n\nIMPLEMENTS: USERMGMT:REQ-001\n"""\n',
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert has_finding(
        findings, check="trace-code", message="USERMGMT:REQ-001"
    ), "a header inside a docstring was counted as a comment"


def case_commented_tag_in_a_data_file_is_not_a_tag():
    """CONVENTIONS.md says a .txt file is not a claim. The fallback leader set
    still let a `#`-prefixed tag in notes.txt satisfy code coverage."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source=None,
        test=None,
        extra_files={
            "notes.txt": "# IMPLEMENTS: USERMGMT:REQ-001\n"
            "# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
            "seed.csv": "# IMPLEMENTS: USERMGMT:REQ-001\n",
        },
    )
    assert has_finding(
        findings, check="trace-code", message="USERMGMT:REQ-001"
    ), "a commented tag in a data file satisfied code coverage"
    assert has_finding(
        findings, check="trace-test", message="USERMGMT:REQ-001"
    ), "a commented tag in a data file satisfied test coverage"


def case_relaxed_gate_counts_a_misplaced_tag_and_says_so():
    """`gate.enforce_tag_roles: false` restores the lenient behaviour for the
    first pass over an existing project — and announces itself as a WARNING, so
    a --strict CI cannot adopt it permanently by accident."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n"
        "# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        test=None,
        config={"gate": {"enforce_tag_roles": False}},
    )
    assert not has_severity(
        findings, "ERROR"
    ), "the relaxed gate still failed the build it exists to unblock"
    assert has_severity(
        findings, "WARNING", check="gate-relaxed"
    ), "a relaxed gate did not announce itself as a warning"


def case_relaxed_gate_still_reports_where_the_tag_belongs():
    """Relaxing the gate buys time, not silence: the misplaced tag is still
    named, as a warning, so the migration has a worklist."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n"
        "# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        test=None,
        relax_tag_roles=True,
    )
    assert has_severity(
        findings, "WARNING", check="tag-role"
    ), "a misplaced tag went unreported under the relaxed gate"
    assert not has_severity(
        findings, "ERROR", check="tag-role"
    ), "the relaxed gate still reported a misplaced tag as an error"


def case_bad_gate_value_is_reported():
    """A misspelt value must not read as "off" — this is the one key that can
    turn the whole rule off."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        config={"gate": {"enforce_tag_roles": "false"}},
    )
    assert has_severity(
        findings, "ERROR", check="config"
    ), "a non-boolean gate.enforce_tag_roles was accepted"
    assert not has_finding(
        findings, check="gate-relaxed"
    ), "a malformed gate value silently relaxed the gate"


REQUIREMENT = "- `REQ-001` (AC-001): The system SHALL sign up users."


def case_wrapped_tag_counts_every_id():
    """`# COVERS: X:REQ-001,` then `#   X:UT-001` dropped UT-001 without a word."""
    cases = {
        "python line comments": (
            os.path.join("tests", "test_users.py"),
            "# COVERS: USERMGMT:REQ-001,\n#   USERMGMT:UT-001\n",
        ),
        "javadoc block comment": (
            os.path.join("src", "test", "java", "UsersTest.java"),
            "/* COVERS: USERMGMT:REQ-001,\n *   USERMGMT:UT-001 */\n",
        ),
        "three-line wrap": (
            os.path.join("tests", "test_users.py"),
            "# COVERS: USERMGMT:REQ-001,\n#   USERMGMT:UT-001,\n#   USERMGMT:UT-001\n",
        ),
    }
    for name, (test_path, header) in cases.items():
        findings = get_findings(
            requirements=[REQUIREMENT],
            source="# IMPLEMENTS: USERMGMT:REQ-001\n",
            test=header,
            test_path=test_path,
        )
        assert not has_finding(
            findings, check="plan-test-uncovered"
        ), "%s: an ID after the wrap was dropped" % (name,)
        assert not has_finding(
            findings, check="tag-continuation"
        ), "%s: a readable continuation was reported as an error" % (name,)


def case_unreadable_continuation_is_an_error():
    """A trailing comma promises IDs; a line that cannot supply them is an ERROR."""
    cases = {
        "prose": "# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001,\n# see the notes\n",
        "blank line between": "# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001,\n\n#   X\n",
        "no comment follows": "# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001,\n",
        "a new tag instead": "# COVERS: USERMGMT:REQ-001,\n# COVERS: USERMGMT:UT-001\n",
    }
    for name, header in cases.items():
        findings = get_findings(
            requirements=[REQUIREMENT],
            source="# IMPLEMENTS: USERMGMT:REQ-001\n",
            test=header,
        )
        assert has_severity(
            findings, "ERROR", check="tag-continuation"
        ), "%s: a comma with nothing readable after it was dropped silently" % (name,)


def case_letter_and_number_tag_id_is_read():
    """A tag for `E2E-A001` must count, not vanish into an unmatched pattern."""
    findings = get_findings(
        requirements=[REQUIREMENT],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001, USERMGMT:E2E-A001\n",
        test_plan_rows=("| UT-001 | REQ-001 |", "| E2E-A001 | REQ-001 |"),
    )
    assert not has_finding(
        findings, check="plan-test-uncovered"
    ), "a COVERS tag for E2E-A001 was not read"
    assert not has_finding(
        findings, check="dangling-tag"
    ), "an E2E-A001 tag was reported as pointing at nothing"
    stray = get_findings(
        requirements=[REQUIREMENT],
        source="# IMPLEMENTS: USERMGMT:REQ-001, USERMGMT:REQ-A002\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001, USERMGMT:E2E-A999\n",
    )
    for undefined_id in ("REQ-A002", "E2E-A999"):
        assert has_finding(
            stray, check="dangling-tag", message=undefined_id
        ), "a tag for the undefined %s was silently ignored" % (undefined_id,)

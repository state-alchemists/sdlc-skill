"""Cases for the functional exemption heading."""

# SPEC: .sdlc/specs/validator/spec.md

import re

from traceability_cases.helpers import (
    DEFAULT_FEATURE_KEY,
    get_finding_message,
    get_findings,
    get_spec_header,
    get_spec_text_findings,
    has_finding,
    load_validator,
)


def case_functional_requirement_without_in_code_verification_is_exempt():
    """A REQ-* may be declared unverifiable in code, under its own heading."""
    findings = get_spec_text_findings(
        get_spec_header(DEFAULT_FEATURE_KEY)
        + "## Requirements\n\n"
        + "- `REQ-001` (AC-001): The system SHALL sign up users.\n"
        + "- `REQ-002` (AC-002): The system SHALL page on-call on repeat failure.\n\n"
        + "## Requirements With No In-Code Verification\n\n"
        + "- `REQ-002`: Paging is verified in production by the on-call review.\n\n"
        + "## Test Plan\n\n| ID | Req |\n|----|-----|\n| UT-001 | REQ-001 |\n",
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert not has_finding(
        findings, check="trace-code", message="REQ-002"
    ), "a REQ-* declared to have no in-code verification was still required in code"
    assert not has_finding(
        findings, check="trace-test", message="REQ-002"
    ), "a REQ-* declared to have no in-code verification still required a test"
    assert has_finding(
        findings, check="outside-code", message="REQ-002"
    ), "the functional exemption was not reported"


def case_requirement_under_the_nfr_heading_warns_and_does_not_exempt():
    """The NFR heading exempts NFR-* only. It used to ignore a REQ-* silently."""
    findings = get_spec_text_findings(
        get_spec_header(DEFAULT_FEATURE_KEY)
        + "## Requirements\n\n"
        + "- `REQ-001` (AC-001): The system SHALL sign up users.\n\n"
        + "## NFRs Validated Outside Code\n\n"
        + "- `REQ-001`: Signup is verified by manual review.\n\n"
        + "## Test Plan\n\n| ID | Req |\n|----|-----|\n| UT-001 | REQ-001 |\n",
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert has_finding(
        findings, check="exemption-heading", message="REQ-001"
    ), "a REQ-* under the NFR-only heading was silently ignored"


def case_functional_heading_does_not_exempt_an_nfr_that_has_a_tag():
    """The exemption is scoped: it must not weaken the normal NFR path."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        nfr_rows=["| NFR-001 | Signup latency | p95 < 200ms | load test in CI |"],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert has_finding(
        findings, check="trace-code", message="NFR-001"
    ), "an NFR with no code tag was exempted by an unrelated heading"


def case_functional_and_nfr_exemption_headings_are_disjoint():
    """A heading matching both patterns exempts everything under it.

    "Requirements Not Verified In Code" matched the NFR pattern and the
    functional one, so one section would have marked its NFRs as outside-code
    AND its REQs as unverified. A heading that means one thing must match one
    pattern.
    """
    validator = load_validator()
    headings = [
        "## Requirements Validated Outside Code",
        "## Requirements With No In-Code Verification",
        "## Requirements Without In-Code Verification",
        "## Requirements Not Verified In Code",
        "## NFRs Validated Outside Code",
    ]
    for heading in headings:
        matches_nfr = validator.is_matching_heading(
            heading, validator.OUTSIDE_CODE_HEADING_PATTERN, []
        )
        matches_functional = validator.is_matching_heading(
            heading, validator.FUNCTIONAL_OUTSIDE_CODE_HEADING_PATTERN, []
        )
        assert not (matches_nfr and matches_functional), (
            "%r matches both exemption headings, so one section would be read as "
            "an NFR exemption and a functional exemption at once" % heading
        )


def case_the_exemption_is_independent_of_the_role_gate():
    """`--relax-tag-roles` loosens where a tag sits, never whether one is
    required. A requirement must not become exempt by relaxing the gate."""
    spec = (
        get_spec_header(DEFAULT_FEATURE_KEY)
        + "## Requirements\n\n"
        + "- `REQ-001` (AC-001): The system SHALL sign up users.\n"
        + "- `REQ-002` (AC-002): The system SHALL page on-call.\n\n"
        + "## NFRs Validated Outside Code\n\n"
        + "- `REQ-002`: Verified by manual review.\n\n"
        + "## Test Plan\n\n| ID | Req |\n|----|-----|\n| UT-001 | REQ-001 |\n"
    )
    for label, config in (
        ("default", None),
        ("relaxed", {"gate": {"enforce_tag_roles": False}}),
    ):
        findings = get_spec_text_findings(
            spec,
            source="# IMPLEMENTS: USERMGMT:REQ-001\n",
            test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
            config=config,
        )
        assert not has_finding(
            findings, check="outside-code", message="REQ-002"
        ), "under the %s gate a REQ-* under the NFR heading was treated as exempt" % (
            label,
        )
        assert has_finding(
            findings, check="trace-code", message="REQ-002"
        ), "under the %s gate REQ-002 stopped being required in code" % (label,)
        assert has_finding(
            findings, check="exemption-heading", message="REQ-002"
        ), "under the %s gate the misplaced exemption stopped being reported" % (label,)


def case_functional_exemption_holds_under_a_relaxed_gate():
    """The exemption works the same whether or not tag roles are enforced."""
    spec = (
        get_spec_header(DEFAULT_FEATURE_KEY)
        + "## Requirements\n\n"
        + "- `REQ-001` (AC-001): The system SHALL sign up users.\n"
        + "- `REQ-002` (AC-002): The system SHALL page on-call.\n\n"
        + "## Requirements With No In-Code Verification\n\n"
        + "- `REQ-002`: Verified by the on-call review.\n\n"
        + "## Test Plan\n\n| ID | Req |\n|----|-----|\n| UT-001 | REQ-001 |\n"
    )
    for config in (None, {"gate": {"enforce_tag_roles": False}}):
        findings = get_spec_text_findings(
            spec,
            source="# IMPLEMENTS: USERMGMT:REQ-001\n",
            test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
            config=config,
        )
        assert not has_finding(
            findings, check="trace-code", message="REQ-002"
        ), "the functional exemption did not hold with config=%r" % (config,)
        assert has_finding(
            findings, check="outside-code", message="REQ-002"
        ), "the functional exemption stopped being reported with config=%r" % (config,)


def case_declared_functional_heading_in_config_resolves():
    """A project may rename the heading; the config key is what makes it legal."""
    findings = get_spec_text_findings(
        get_spec_header(DEFAULT_FEATURE_KEY)
        + "## Requirements\n\n"
        + "- `REQ-001` (AC-001): The system SHALL sign up users.\n"
        + "- `REQ-002` (AC-002): The system SHALL page on-call.\n\n"
        + "## Verifikasi Manual\n\n"
        + "- `REQ-002`: Verified by the on-call review.\n\n"
        + "## Test Plan\n\n| ID | Req |\n|----|-----|\n| UT-001 | REQ-001 |\n",
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        config={"headings": {"outside_code_functional": ["## Verifikasi Manual"]}},
    )
    assert not has_finding(
        findings, check="trace-code", message="REQ-002"
    ), "a project-declared functional exemption heading was not honoured"


def case_the_warning_names_a_heading_that_actually_exempts():
    """An error message that sends the user to a heading which does not work is
    worse than no message: they follow it and the build stays red."""
    validator = load_validator()
    findings = get_spec_text_findings(
        get_spec_header(DEFAULT_FEATURE_KEY)
        + "## Requirements\n\n"
        + "- `REQ-001` (AC-001): The system SHALL sign up users.\n\n"
        + "## NFRs Validated Outside Code\n\n"
        + "- `REQ-001`: Verified by manual review.\n\n"
        + "## Test Plan\n\n| ID | Req |\n|----|-----|\n| UT-001 | REQ-001 |\n",
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    warning = get_finding_message(findings, check="exemption-heading")
    assert warning, "a REQ-* under the NFR-only heading produced no warning"
    quoted = re.findall(r"'(##[^']+)'", warning)
    assert quoted, "the warning names no heading to use instead"
    for heading in quoted:
        assert validator.is_matching_heading(
            heading, validator.FUNCTIONAL_OUTSIDE_CODE_HEADING_PATTERN, []
        ), "the warning recommends %r, which does not match the functional heading" % (
            heading,
        )

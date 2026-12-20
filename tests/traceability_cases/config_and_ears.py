"""Cases for project configuration and the EARS diagnostics."""

# SPEC: .sdlc/specs/validator/spec.md

import os

from traceability_cases.helpers import (
    get_ears_findings,
    get_findings,
    has_finding,
)


def case_missing_config_uses_built_in_defaults():
    """A project that has never seen .sdlc/config.json validates silently."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert not has_finding(
        findings, check="config"
    ), "an absent config produced a finding; defaults must be silent"


def case_malformed_config_is_reported_not_ignored():
    """Silently ignoring a layout declaration would report real tags as missing."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        config="{not json at all",
    )
    assert has_finding(
        findings, check="config", message="not valid JSON"
    ), "a malformed config.json was silently ignored"


def case_config_source_override_reclassifies_a_path():
    """A `testing/` package holds helpers, not tests. The project says so."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        source_path=os.path.join("src", "testing", "fixtures.py"),
        config={"layout": {"source_overrides": ["src/testing/*"]}},
    )
    assert not has_finding(
        findings, check="trace-code"
    ), "layout.source_overrides did not reclassify the path as source"
    assert not has_finding(
        findings, check="tag-role"
    ), "an overridden path still reported a tag-role finding"


def case_generated_and_vendored_globs_are_accepted_and_skipped():
    """ANNOTATION.md tells projects to declare these globs; the validator used to
    call them unknown keys, which failed the recommended `--strict` CI gate. A
    tag in a generated file is wiped on regeneration, so it must not count."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source=None,
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        extra_files={"gen/users_pb.py": "# IMPLEMENTS: USERMGMT:REQ-001\n"},
        config={"layout": {"generated_globs": ["gen/*"], "vendored_globs": []}},
    )
    assert not has_finding(
        findings, check="config"
    ), "layout.generated_globs / vendored_globs reported as unknown config keys"
    assert has_finding(
        findings, check="trace-code", message="USERMGMT:REQ-001"
    ), "a tag inside a generated file satisfied code coverage"


def case_oversized_file_skip_is_reported():
    """A silently skipped file made a real tag vanish with no explanation."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n" + ("# pad\n" * 200),
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        config={"scan": {"max_file_bytes": 64}},
    )
    assert has_finding(
        findings, check="skipped-file", message="src/users.py"
    ), "an oversized file was skipped without saying so"


def case_vague_requirement_term_is_flagged():
    """ "fast and user-friendly" is exactly what sdlc-plan Phase 2 forbids."""
    findings = get_ears_findings("The system SHALL be fast and user-friendly.")
    assert has_finding(
        findings, check="ears", message="unverifiable term"
    ), "an untestable requirement passed the EARS check"


def case_compound_requirement_is_flagged():
    """One requirement, one SHALL — that is what EARS is for."""
    findings = get_ears_findings(
        "WHEN a user signs up, the system SHALL send mail and SHALL log it "
        "and SHALL bill them."
    )
    assert has_finding(
        findings, check="ears", message="SHALL clauses"
    ), "three requirements crammed into one line passed the EARS check"


def case_non_ears_leading_keyword_is_flagged():
    """AFTER looks like a keyword and is not one."""
    findings = get_ears_findings(
        "AFTER the user logs in, the system SHALL redirect to the dashboard."
    )
    assert has_finding(
        findings, check="ears", message="not an EARS keyword"
    ), "a non-EARS opening keyword passed"
    assert has_finding(
        findings, check="ears", message="use WHEN"
    ), "the migration hint for AFTER was not offered"


def case_requirement_without_a_subject_is_flagged():
    """A bare SHALL names nobody and demands nothing."""
    findings = get_ears_findings("SHALL")
    assert has_finding(
        findings, check="ears", message="no subject before SHALL"
    ), "a requirement with no subject passed"


def case_canonical_composite_where_if_then_is_not_deprecated():
    """CONVENTIONS.md endorses this shape; the validator used to flag it."""
    findings = get_ears_findings(
        "WHERE the audit module is included, IF the record is deleted, THEN "
        "the system SHALL write an audit row."
    )
    assert not has_finding(
        findings, check="ears"
    ), "the canonical WHERE/IF/THEN composite was flagged as deprecated"


def case_ears_keyword_inside_quoted_copy_is_not_deprecated():
    """UNLESS inside UI copy is a string the system emits, not a keyword."""
    findings = get_ears_findings(
        "WHEN validation fails, the system SHALL display "
        '"Access denied UNLESS you verify your email".'
    )
    assert not has_finding(
        findings, check="ears"
    ), "an EARS keyword inside quoted copy was read as the deprecated dialect"


def case_apostrophes_do_not_hide_a_shall():
    """Two possessives are not a quoted span: the SHALL between them is read."""
    findings = get_ears_findings(
        "WHILE a spec's status is draft, the validator SHALL report the spec's "
        "missing tags as one finding."
    )
    assert not has_finding(
        findings, check="ears"
    ), "the text between two apostrophes was blanked as quoted copy"
    findings = get_ears_findings(
        "WHEN a user's order ships, the system SHALL send mail and SHALL bill "
        "the user's card."
    )
    assert has_finding(
        findings, check="ears", message="SHALL clauses"
    ), "a compound requirement hid between two possessives"
    findings = get_ears_findings(
        "WHEN validation fails, the system SHALL display 'Access denied UNLESS "
        "verified'."
    )
    assert not has_finding(findings, check="ears"), "single-quoted copy was read"

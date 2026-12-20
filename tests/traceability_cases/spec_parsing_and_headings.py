"""Cases for spec parsing, fences, and project-owned headings."""

# SPEC: .sdlc/specs/validator/spec.md


from traceability_cases.helpers import (
    get_findings,
    get_matching_findings,
    get_spec_text_findings,
    has_finding,
)


def case_fenced_example_in_a_spec_is_not_a_definition():
    """A spec that SHOWS the REMOVED form is documenting it, not using it."""
    findings = get_findings(
        requirements=[
            "- `REQ-001` (AC-001): The system SHALL sign up users.",
            "",
            "How to retire a requirement:",
            "",
            "```",
            "- `REQ-001` (AC-001): REMOVED (2026-01-01) — example only",
            "```",
        ],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert not has_finding(
        findings, check="recycled-id"
    ), "a fenced example retired the real requirement"


def case_prose_mentioning_a_requirement_id_is_not_a_definition():
    """`- REQ-001 was the hardest one` defines nothing."""
    findings = get_findings(
        requirements=[
            "- `REQ-001` (AC-001): The system SHALL sign up users.",
            "",
            "### Notes",
            "- REQ-001 was the hardest one to get right.",
        ],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert not has_finding(
        findings, check="dup-id"
    ), "a prose bullet mentioning an ID was read as a second definition"


def case_ac_citation_without_a_colon_is_checked():
    """A missing colon used to disable the citation check silently."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-042) The system SHALL sign up users."],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        problem_brief="- [ ] `AC-001` (US-001): A user can sign up.\n",
    )
    assert has_finding(
        findings, check="ac-citation", message="AC-042"
    ), "a citation on a colon-less line was never checked"


def case_prose_mentioning_an_ac_does_not_define_it():
    """`- AC-777 was DELETED in March` is not a definition."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-777): The system SHALL sign up users."],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        problem_brief="- [ ] `AC-001` (US-001): A user can sign up.\n"
        "\n## Changelog\n- AC-777 was DELETED in March.\n",
    )
    assert has_finding(
        findings, check="ac-citation", message="AC-777"
    ), "an AC the brief merely mentions was accepted as defined"


def case_test_plan_row_for_a_removed_requirement_errors():
    """A row planning a retired requirement is dead weight that reads as real."""
    findings = get_findings(
        requirements=[
            "- `REQ-001` (AC-001): The system SHALL sign up users.",
            "- `REQ-002` (AC-001): REMOVED (2026-01-01) — dropped.",
        ],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001, USERMGMT:UT-002\n",
        test_plan_rows=["| UT-001 | REQ-001 |", "| UT-002 | REQ-002 |"],
    )
    assert has_finding(
        findings, check="plan-stale-row", message="REQ-002"
    ), "a test-plan row for a REMOVED requirement was not reported"


def case_nested_code_fence_does_not_flip_parity():
    """Documenting Markdown inside Markdown used to hide the rest of the file."""
    findings = get_findings(
        requirements=[
            "````markdown",
            "```",
            "````",
            "",
            "- `REQ-001` (AC-001): The system SHALL sign up users.",
        ],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert not has_finding(
        findings, check="trace-code"
    ), "a nested fence swallowed the requirements that followed it"


def case_renamed_test_plan_heading_still_resolves():
    """The README invites editing templates; a rename must not break parsing."""
    findings = get_spec_text_findings(
        "# Feature Spec: Demo\n\n**Feature Key:** USERMGMT\n\n"
        "## Requirements\n\n- `REQ-001` (AC-001): The system SHALL sign up users.\n"
        "\n## Tests\n\n| ID | Req |\n|----|-----|\n| UT-001 | REQ-001 |\n"
    )
    assert not has_finding(
        findings, check="missing-test-plan"
    ), "a renamed test-plan heading was not recognised"
    assert not has_finding(
        findings, check="dangling-tag"
    ), "a renamed test-plan heading turned its UT ids into dangling tags"


def case_reworded_outside_code_heading_still_exempts():
    """The exemption is the meaning of the heading, not its exact wording."""
    findings = get_spec_text_findings(
        "# Feature Spec: Demo\n\n**Feature Key:** USERMGMT\n\n"
        "## Requirements\n\n- `REQ-001` (AC-001): The system SHALL sign up users.\n"
        "\n| ID | Requirement | Target | Validated By |\n|--|--|--|--|\n"
        "| NFR-001 | TLS everywhere | 1.3 | terraform |\n"
        "\n## NFRs Validated Outside Code by Infrastructure\n"
        "- `NFR-001`: TLS everywhere — terraform\n"
        "\n## Test Plan\n\n| ID | Req |\n|----|-----|\n| UT-001 | REQ-001 |\n"
    )
    assert not has_finding(
        findings, check="dup-id"
    ), "re-listing an NFR under a reworded heading produced a duplicate-id error"
    assert not has_finding(
        findings, check="trace-code", message="NFR-001"
    ), "a reworded exemption heading lost the NFR exemption"


def case_unbolded_feature_key_is_read():
    """Dropping the asterisks still declares a key; it used to vanish silently."""
    findings = get_spec_text_findings(
        "# Feature Spec: Demo\n\nFeature Key: PAYMENTS\n\n"
        "## Requirements\n\n- `REQ-001` (AC-001): The system SHALL sign up users.\n"
        "\n## Test Plan\n\n| ID | Req |\n|----|-----|\n| UT-001 | REQ-001 |\n",
        source="# IMPLEMENTS: PAYMENTS:REQ-001\n",
        test="# COVERS: PAYMENTS:REQ-001, PAYMENTS:UT-001\n",
    )
    assert not has_finding(
        findings, check="trace-code"
    ), "an unbolded Feature Key was ignored and the key defaulted to the slug"


def case_localised_heading_declared_in_config_resolves():
    """A non-English team renames the heading and says so in config.json."""
    findings = get_spec_text_findings(
        "# Feature Spec: Demo\n\n**Feature Key:** USERMGMT\n\n"
        "## Requirements\n\n- `REQ-001` (AC-001): The system SHALL sign up users.\n"
        "\n## Rencana Pengujian\n\n| ID | Req |\n|----|-----|\n| UT-001 | REQ-001 |\n",
        config={"headings": {"test_plan": ["Rencana Pengujian"]}},
    )
    assert not has_finding(
        findings, check="missing-test-plan"
    ), "a test-plan heading declared in config.json was not recognised"


PLAN_SPEC_HEAD = (
    "# Feature Spec: Demo\n\n**Feature Key:** USERMGMT\n\n"
    "## Requirements\n\n- `REQ-001` (AC-001): The system SHALL sign up users.\n\n"
)


def case_letter_and_number_test_plan_id_is_checked():
    """`E2E-A001` matched no ID pattern, so a planned test nothing covered passed."""
    spec_text = PLAN_SPEC_HEAD + (
        "## Test Plan\n\n| ID | Req |\n|----|-----|\n"
        "| UT-001 | REQ-001 |\n| E2E-A001 | REQ-001 |\n"
    )
    untagged = get_spec_text_findings(spec_text)
    assert has_finding(
        untagged, check="plan-test-uncovered", message="E2E-A001"
    ), "a planned E2E-A001 that no test covers was never checked"
    tagged = get_spec_text_findings(
        spec_text,
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001, USERMGMT:E2E-A001\n",
    )
    assert not has_finding(
        tagged, check="plan-test-uncovered"
    ), "a COVERS tag for E2E-A001 did not satisfy the planned row"
    assert not has_finding(
        tagged, check="dangling-tag"
    ), "a COVERS tag for E2E-A001 was reported as pointing at nothing"


def case_duplicate_test_plan_id_errors():
    """Two `UT-001` rows used to pass; the error sits at the second row's line."""
    spec_text = PLAN_SPEC_HEAD + (
        "## Test Plan\n\n| ID | Req |\n|----|-----|\n"
        "| UT-001 | REQ-001 |\n| UT-001 | REQ-001 |\n"
    )
    findings = get_spec_text_findings(spec_text)
    duplicates = get_matching_findings(findings, severity="ERROR", check="duplicate-id")
    assert len(duplicates) == 1, "a repeated test-plan ID was not reported once"
    row_lines = [
        number
        for number, line in enumerate(spec_text.splitlines(), 1)
        if line == "| UT-001 | REQ-001 |"
    ]
    second_row_line = row_lines[1]
    assert duplicates[0][3].endswith(
        "spec.md:%d" % second_row_line
    ), "duplicate-id is not anchored at the second row: %s" % (duplicates[0][3],)


def case_prose_under_the_test_plan_is_not_read_as_ids():
    """'Retired: `UT-048`–`UT-052`' made two phantom planned tests."""
    findings = get_spec_text_findings(
        PLAN_SPEC_HEAD
        + "## Test Plan\n\nRetired: `UT-048`–`UT-052`; see UT-099 in the notes.\n\n"
        "| ID | Req |\n|----|-----|\n| UT-001 | REQ-001 |\n"
    )
    assert not has_finding(
        findings, check="plan-test-uncovered"
    ), "prose under the Test Plan was read as planned test IDs"


def case_prose_under_the_nfr_heading_is_not_an_nfr_definition():
    """Only a table row's first cell defines an NFR in that section."""
    findings = get_spec_text_findings(
        PLAN_SPEC_HEAD + "## Non-Functional Requirements\n\n"
        "| ID | Requirement | Target | Validated By |\n|----|----|----|----|\n"
        "| NFR-001 | Stays fast | 1s | review |\n\n"
        "- `NFR-009`: retired last quarter\n\n"
        "## Test Plan\n\n| ID | Req |\n|----|-----|\n| UT-001 | REQ-001 |\n",
        source="# IMPLEMENTS: USERMGMT:REQ-001, USERMGMT:NFR-001\n",
    )
    assert not has_finding(
        findings, check="trace-code", message="NFR-009"
    ), "a bullet under the NFR heading was read as an NFR definition"
    assert has_finding(
        findings, check="trace-test", message="NFR-001"
    ), "the NFR table row stopped being a definition"

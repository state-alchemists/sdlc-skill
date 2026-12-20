"""Cases for skipped tests, retired requirements, NFR exemptions, and test plans."""

# SPEC: .sdlc/specs/validator/spec.md


from traceability_cases.helpers import (
    get_findings,
    has_finding,
)


# --------------------------------------------------------------------------
# Cases
# --------------------------------------------------------------------------
def case_a_skipped_test_still_carries_its_covers_and_says_so():
    """A COVERS: header on a skipped test is a requirement tagged, not tested.

    The gate counts headers, so a module switched off wholesale still satisfies
    coverage. A WARNING rather than an ERROR: a file may skip one case and run
    nine, and the header cannot say which. The tag keeps counting, so the
    finding adds information without inventing a new failure.
    """
    findings = get_findings(
        requirements=[
            "- `REQ-001` (AC-001): WHEN an admin deletes an account, the system "
            "SHALL revoke all sessions."
        ],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n"
        "import pytest\n"
        "pytestmark = pytest.mark.skip(reason='later')\n",  # skipped-cover-ok
    )
    assert has_finding(findings, check="skipped-cover", message="line 3"), findings
    assert has_finding(
        findings, check="skipped-cover", message="REQ-001"
    ), "the skipped-cover finding does not name the requirement the file covers"
    assert not has_finding(findings, check="trace-test"), (
        "a skipped test stopped counting as coverage — the finding is a warning, "
        "and turning it into a second failed build is not what was asked for"
    )


def case_a_deliberate_skip_can_say_so_on_its_own_line():
    """The per-line escape, for a file that skips one case and runs the rest."""
    findings = get_findings(
        requirements=[
            "- `REQ-001` (AC-001): WHEN an admin deletes an account, the system "
            "SHALL revoke all sessions."
        ],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n"
        "import pytest\n"
        "pytestmark = pytest.mark.skip(reason='later')  # skipped-cover-ok\n",  # skipped-cover-ok
    )
    assert not has_finding(findings, check="skipped-cover"), findings


def case_requirement_mentioning_a_removed_thing_stays_active():
    """A requirement whose prose contains "removed" is not a retired requirement."""
    findings = get_findings(
        requirements=[
            "- `REQ-001` (AC-001): WHEN an admin deletes an account, the system "
            "SHALL revoke all sessions of the removed user."
        ],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert not has_finding(
        findings, check="dangling-tag"
    ), "a live requirement was retired, orphaning its tags"
    assert not has_finding(
        findings, check="trace-code"
    ), "coverage was silently skipped for a live requirement"


def case_genuinely_removed_requirement_is_retired():
    """`REQ-NNN: REMOVED (date) — reason` demands no implementation."""
    findings = get_findings(
        requirements=[
            "- `REQ-001` (AC-001): The system SHALL hash passwords.",
            "- `REQ-002`: REMOVED (2026-01-11) — superseded by REQ-001.",
        ],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    for check in ("trace-code", "trace-test", "plan-coverage", "ears"):
        assert not has_finding(findings, check=check, message="REQ-002"), (
            "a retired requirement still produced a %s finding" % check
        )


def case_canonical_ears_is_not_flagged_as_deprecated():
    """The English words "as" and "unless" inside canonical EARS are not keywords."""
    findings = get_findings(
        requirements=[
            "- `REQ-001` (AC-001): IF a file is uploaded as a draft, THEN the "
            "system SHALL keep it private.",
            "- `REQ-002` (AC-002): The system SHALL reject a login unless the "
            "account is verified.",
        ],
        source="# IMPLEMENTS: USERMGMT:REQ-001, USERMGMT:REQ-002\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:REQ-002, USERMGMT:UT-001\n",
    )
    assert not has_finding(
        findings, check="ears"
    ), "canonical EARS was reported as the deprecated dialect"


def case_deprecated_ears_is_still_flagged():
    """Uppercase AS/THEN and ALWAYS SHALL remain deprecated-dialect warnings."""
    findings = get_findings(
        requirements=[
            "- `REQ-001` (AC-001): AS the cache is cold, THEN the system SHALL warm it.",
            "- `REQ-002` (AC-002): The system ALWAYS SHALL log access.",
            "- `REQ-003` (AC-003): The system rejects bad input.",
        ],
        source="# IMPLEMENTS: USERMGMT:REQ-001, USERMGMT:REQ-002, USERMGMT:REQ-003\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:REQ-002, USERMGMT:REQ-003, "
        "USERMGMT:UT-001\n",
    )
    for requirement_id in ("REQ-001", "REQ-002", "REQ-003"):
        assert has_finding(findings, check="ears", message=requirement_id), (
            "%s should have been flagged" % requirement_id
        )


def case_nfr_validated_by_a_test_in_ci_is_enforced():
    """CI is where validation runs, not what performs it — no exemption."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        nfr_rows=["| NFR-001 | Signup latency | p95 < 200ms | load test in CI |"],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert has_finding(
        findings, check="trace-code", message="NFR-001"
    ), "an NFR validated by a test in CI was silently exempted"


def case_nfr_validated_by_infra_is_exempt():
    """An NFR listed under the outside-code heading needs no IMPLEMENTS/COVERS."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        nfr_rows=["| NFR-001 | Backup retention | 30 days | infra policy |"],
        outside_code_nfrs=["- `NFR-001`: Backup retention — validated by infra policy"],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert not has_finding(
        findings, check="trace-code", message="NFR-001"
    ), "an infra-validated NFR was required to appear in code"
    assert has_finding(
        findings, check="outside-code", message="NFR-001"
    ), "the exemption was not reported"


def case_folded_test_plan_ids_are_valid_targets():
    """UT ids defined in the spec's own Test Plan resolve for COVERS tags."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert not has_finding(
        findings, check="dangling-tag"
    ), "a UT id from the spec's Test Plan did not resolve"


def case_legacy_test_plan_ids_are_valid_targets():
    """A pre-merge project keeps its plan in a separate file; its ids still resolve."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        test_plan_rows=None,
        legacy_test_plan="| ID | Req |\n|----|-----|\n| UT-001 | REQ-001 |\n",
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert not has_finding(
        findings, check="dangling-tag"
    ), "a UT id from a legacy test-plan.md did not resolve"
    assert has_finding(
        findings, check="legacy-test-plan"
    ), "the legacy test plan was not reported for migration"


def case_legacy_list_test_plan_ids_are_valid_targets():
    """An old test-plan.md written as a list still plans its tests; prose does not."""
    plan = (
        "# Test plan\n\n- UT-001 \u2014 sign-up stores the user\n"
        "2. `UT-002`: duplicate e-mail is refused\n\n"
        "UT-009 is mentioned here only in passing.\n"
    )
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        test_plan_rows=None,
        legacy_test_plan=plan,
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001, USERMGMT:UT-002\n",
    )
    assert not has_finding(
        findings, check="dangling-tag"
    ), "a UT id from a list-style legacy test-plan.md did not resolve"
    assert not has_finding(
        findings, check="plan-test-uncovered", message="UT-009"
    ), "an ID mentioned in prose was read as a planned test"


def case_missing_test_plan_warns():
    """A spec with no plan anywhere is a warning, not silence."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        test_plan_rows=None,
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001\n",
    )
    assert has_finding(
        findings, check="missing-test-plan"
    ), "a spec with no test plan passed silently"

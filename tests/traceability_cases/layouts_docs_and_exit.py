"""Cases for legacy layout, docs root, AC citations, exit codes, and slugs."""

# SPEC: .sdlc/specs/validator/spec.md

import contextlib
import io
import os
import shutil
import tempfile

from traceability_cases.helpers import (
    DEFAULT_FEATURE_KEY,
    get_findings,
    get_spec_header,
    get_spec_text_findings,
    has_finding,
    has_severity,
    load_validator,
    run_validator,
    write_file,
    write_spec,
)


def case_plain_docs_directory_is_not_legacy():
    """Most projects have a docs/. It is evidence of nothing."""
    with tempfile.TemporaryDirectory() as root:
        write_spec(
            root,
            "user-mgmt",
            ["- `REQ-001` (AC-001): The system SHALL sign up users."],
            nfr_rows=None,
            test_plan_rows=["| UT-001 | REQ-001 |"],
        )
        write_file(root, os.path.join("docs", "index.md"), "# Our docs\n")
        write_file(root, os.path.join("docs", "ARCHITECTURE.md"), "# Ours too\n")
        findings = run_validator(root)
    assert not has_finding(
        findings, check="legacy-layout"
    ), "a project's own docs/ directory was reported as a legacy SDLC layout"


def case_legacy_steering_documents_are_detected():
    """The files /sdlc-init writes, at their pre-.sdlc/ path, are the real signal."""
    with tempfile.TemporaryDirectory() as root:
        write_spec(
            root,
            "user-mgmt",
            ["- `REQ-001` (AC-001): The system SHALL sign up users."],
            nfr_rows=None,
            test_plan_rows=["| UT-001 | REQ-001 |"],
        )
        write_file(root, os.path.join("docs", "product.md"), "# Product\n")
        findings = run_validator(root)
    assert has_finding(
        findings, check="legacy-layout", message="steering docs"
    ), "legacy steering documents were not reported"
    assert has_severity(
        findings, "WARNING", check="legacy-layout"
    ), "a legacy layout must be a WARNING, not a collapsed INFO line"


def case_declared_docs_root_is_the_canonical_target():
    """A project that keeps its documents at `_docs` is not told to relocate them.

    Without this, the key would fix nothing: `docs_root` would say where the
    documents belong while `legacy-layout` still compared them against
    `.sdlc/docs` and reported a migration with nowhere to go.
    """
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        config={"layout": {"docs_root": "_docs"}},
        extra_files={
            os.path.join("docs", "product.md"): "# Product\n",
            os.path.join("_docs", "product.md"): "# Product\n",
        },
    )
    assert not has_finding(
        findings, check="legacy-layout", message="steering docs"
    ), "documents already at the declared docs root were reported as a legacy layout"


def case_docs_root_outside_the_project_is_rejected():
    """A root that escapes the repository points a reader at a tree it does not own.

    `..` also makes the canonical target of a legacy artifact ambiguous, so both
    are refused rather than normalised into something plausible.
    """
    for declared in ("../outside", "/abs/docs", "docs/../elsewhere", "   "):
        findings = get_findings(
            requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
            source="# IMPLEMENTS: USERMGMT:REQ-001\n",
            test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
            config={"layout": {"docs_root": declared}},
        )
        assert has_finding(
            findings, check="config", message="docs_root"
        ), "layout.docs_root accepted %r" % (declared,)


def case_unknown_ac_citation_errors():
    """An AC renumbered upstream leaves specs citing an id that no longer exists."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-042): The system SHALL sign up users."],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        problem_brief="- [ ] `AC-001` (US-001): A user can sign up.\n",
    )
    assert has_finding(
        findings, check="ac-citation", message="AC-042"
    ), "a requirement citing an AC the brief does not define was accepted"


def case_known_ac_citation_is_accepted():
    """The common case must stay silent, or the check is unusable."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        problem_brief="- [ ] `AC-001` (US-001): A user can sign up.\n",
    )
    assert not has_finding(
        findings, check="ac-citation"
    ), "a valid AC citation was reported as unknown"


def case_acceptance_criterion_no_requirement_cites_is_reported():
    """The upstream half of the chain: an AC with no requirement was silent.

    INFO, not WARNING -- after /sdlc-plan most ACs are unspecified backlog,
    and a warning would fail every mid-project --strict gate. A retired
    requirement's citation does not count, and a --feature run stays quiet,
    since an AC belongs to the project rather than to the feature in scope.
    """
    brief = (
        "- [ ] `AC-001` (US-001): A user can sign up.\n"
        "- [ ] `AC-002` (US-001): A user can reset a password.\n"
        "- [ ] `AC-003` (US-001): A user can delete the account.\n"
    )
    requirements = [
        "- `REQ-001` (AC-001): The system SHALL sign up users.",
        "- `REQ-002` (AC-003): REMOVED (2026-03-01) — out of scope.",
    ]
    tagged = dict(
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        problem_brief=brief,
    )
    findings = get_findings(requirements=requirements, **tagged)
    assert has_finding(
        findings, check="ac-uncited", message="AC-002"
    ), "an AC no requirement cites was not reported"
    assert has_finding(
        findings, check="ac-uncited", message="AC-003"
    ), "a citation from a REMOVED requirement still counted as coverage"
    assert not has_finding(
        findings, check="ac-uncited", message="AC-001"
    ), "a cited AC was reported as uncited"
    assert not has_severity(
        findings, "WARNING", check="ac-uncited"
    ), "uncited ACs must not fail --strict: they are normal backlog"
    scoped = get_findings(requirements=requirements, only_feature="user-mgmt", **tagged)
    assert not has_finding(
        scoped, check="ac-uncited"
    ), "a --feature run reported project-level ACs"


def case_exit_code_reflects_the_worst_finding():
    """CI reads only the exit code: 2 on an error, 1 on a warning under
    --strict, 0 otherwise."""
    validator = load_validator()
    root = tempfile.mkdtemp()
    try:
        write_spec(
            root,
            "user-mgmt",
            ["- `REQ-001` (AC-001): The system SHALL sign up users."],
            None,
            ("| UT-001 | REQ-001 |",),
        )
        arguments = ["--root", root]
        with contextlib.redirect_stdout(io.StringIO()):
            assert validator.main(arguments) == 2, "an untraced requirement exited 0"
            write_file(root, "src/users.py", "# IMPLEMENTS: USERMGMT:REQ-001\n")
            write_file(root, "tests/test_users.py", "# COVERS: USERMGMT:REQ-001\n")
            assert (
                validator.main(arguments) == 0
            ), "warnings alone failed a non-strict run"
            assert (
                validator.main(arguments + ["--strict"]) == 1
            ), "a warning (UT-001 uncovered) did not fail --strict"
    finally:
        shutil.rmtree(root, ignore_errors=True)


def case_repeating_a_requirement_under_an_exemption_keeps_its_definition():
    """Found by running the gate on this repository: the exemption note under
    `## Requirements With No In-Code Verification` replaced the requirement's
    text and citation, so the note was EARS-checked and the AC the real
    definition cites was reported as uncited."""
    spec_text = (
        get_spec_header(DEFAULT_FEATURE_KEY) + "## Requirements\n\n"
        "- `REQ-001` (AC-001): The system SHALL sign up users.\n\n"
        "## Requirements With No In-Code Verification\n\n"
        "- `REQ-001`: implemented in a process — reviewed quarterly.\n\n"
        "## Test Plan\n\n| ID | Req |\n|----|-----|\n| UT-001 | REQ-001 |\n"
    )
    findings = get_spec_text_findings(
        spec_text,
        extra_files={
            ".sdlc/requirements/problem-brief.md": "- `AC-001` (US-001): Sign up.\n"
        },
    )
    assert not has_finding(
        findings, check="ears"
    ), "the exemption note was EARS-checked in place of the requirement"
    assert not has_finding(
        findings, check="ac-uncited", message="AC-001"
    ), "the exemption note replaced the requirement's AC citation"


def case_planned_test_that_nothing_covers_warns():
    """A test plan row with no test behind it is a gap the validator can see."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        test_plan_rows=["| UT-001 | REQ-001 |", "| UT-002 | REQ-001 |"],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
    )
    assert has_finding(
        findings, check="plan-test-uncovered", message="UT-002"
    ), "a planned test that no test file covers passed silently"


def case_unknown_feature_slug_errors():
    """A mistyped --feature used to exit 0, buying /sdlc-review a green APPROVE."""
    with tempfile.TemporaryDirectory() as root:
        write_spec(
            root,
            "user-mgmt",
            ["- `REQ-001` (AC-001): The system SHALL sign up users."],
            nfr_rows=None,
            test_plan_rows=["| UT-001 | REQ-001 |"],
        )
        findings = run_validator(root, only_feature="user-mgmtt")
    assert has_finding(
        findings, check="unknown-feature", message="user-mgmtt"
    ), "a --feature slug with no spec was not reported"
    assert has_severity(
        findings, "ERROR", check="unknown-feature"
    ), "an unknown --feature slug was reported below ERROR, so the gate still passes"
    assert has_finding(
        findings, check="unknown-feature", message="user-mgmt."
    ), "the error did not name the features that do exist"

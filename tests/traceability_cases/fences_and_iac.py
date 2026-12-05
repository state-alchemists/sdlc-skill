"""Cases for unclosed fences and SQL/IaC file roles."""

# SPEC: .sdlc/specs/validator/spec.md

import os

from traceability_cases.helpers import (
    DEFAULT_FEATURE_KEY,
    get_findings,
    get_spec_header,
    get_spec_text_findings,
    has_finding,
)


def case_unclosed_fence_in_a_spec_is_reported():
    """Everything after an unclosed fence is blanked, so a requirement below it
    stops existing. That has to be said, not inferred from dangling tags."""
    findings = get_spec_text_findings(
        get_spec_header(DEFAULT_FEATURE_KEY)
        + "## Requirements\n\n"
        + "- `REQ-001` (AC-001): The system SHALL sign up users.\n\n"
        + "```python\nsignup()\n\n"
        + "- `REQ-002` (AC-002): The system SHALL email a receipt.\n\n"
        + "## Test Plan\n\n| UT-001 | REQ-001 |\n"
    )
    assert has_finding(
        findings, check="unclosed-fence"
    ), "an unclosed fence blanked the rest of the spec without saying so"


def case_unclosed_fence_in_a_brief_is_reported():
    """The same failure in the problem brief: every AC below the fence
    disappears, and each requirement citing one reports as citing an undefined
    AC."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        problem_brief="# Brief\n\n```text\nexample\n\n- AC-001: A user signs up.\n",
    )
    assert has_finding(
        findings, check="unclosed-fence"
    ), "an unclosed fence in the brief hid every AC it defines"


def case_terraform_native_test_is_classified_as_a_test():
    """`.tftest.hcl` is Terraform's test runner; it exits non-zero on failure."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        extra_files={
            os.path.join("modules", "db", "main.tf"): (
                "# SPEC: .sdlc/specs/user-mgmt/spec.md\n"
                "# IMPLEMENTS: USERMGMT:REQ-001\n"
                'resource "aws_db_instance" "main" {}\n'
            ),
            os.path.join("modules", "db", "main.tftest.hcl"): (
                '# COVERS: USERMGMT:REQ-001\nrun "plan" {}\n'
            ),
        },
    )
    assert not has_finding(
        findings, check="tag-role"
    ), "a .tftest.hcl file was not recognised as a test"


def case_dot_tf_and_sql_files_are_scanned_as_source():
    """`.tf` and `.sql` carry `#` and `--` headers; both are implementable code."""
    findings = get_findings(
        requirements=["- `REQ-001` (AC-001): The system SHALL sign up users."],
        source="# IMPLEMENTS: USERMGMT:REQ-001\n",
        test="# COVERS: USERMGMT:REQ-001, USERMGMT:UT-001\n",
        extra_files={
            os.path.join("terraform", "infra.tf"): (
                "# IMPLEMENTS: USERMGMT:REQ-001\n"
                'resource "aws_s3_bucket" "logs" {}\n'
            ),
            os.path.join("migrations", "0001_init.sql"): (
                "-- IMPLEMENTS: USERMGMT:REQ-001\nCREATE TABLE t (id int);\n"
            ),
        },
    )
    assert not has_finding(
        findings, check="tag-role"
    ), "a tag in .tf or .sql was not read from a source file"

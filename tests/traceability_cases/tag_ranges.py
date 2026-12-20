"""Cases for `KEY:REQ-001..005` ID ranges in IMPLEMENTS:/COVERS: tags."""

# SPEC: .sdlc/specs/validator/spec.md

from sdlc.traceability.tags import parse_traceability_tags
from traceability_cases.helpers import (
    get_findings,
    get_matching_findings,
    has_finding,
    load_validator,
)

REQUIREMENTS = [
    "- `REQ-00%d` (AC-001): WHEN an admin acts, the system SHALL answer %d." % (n, n)
    for n in (1, 2, 3)
]
PLAN_ROWS = tuple("| UT-00%d | REQ-00%d |" % (n, n) for n in (1, 2, 3))
HEADER_LEAD = "# SPEC: .sdlc/specs/user-mgmt/spec.md\n"


def get_range_findings(source, test, requirements=REQUIREMENTS, rows=PLAN_ROWS):
    return get_findings(
        requirements=list(requirements),
        source=source,
        test=test,
        test_plan_rows=rows,
    )


def case_a_range_stands_for_every_id_it_spans():
    """`USERMGMT:REQ-001..003` is the same claim as listing the three IDs."""
    findings = get_range_findings(
        "# IMPLEMENTS: USERMGMT:REQ-001..003\n",
        "# COVERS: USERMGMT:REQ-001..003, USERMGMT:UT-001..003\n",
    )
    bad = [f for f in findings if f[0] in ("ERROR", "WARNING")]
    assert not bad, "a range did not count as its IDs: %s" % bad
    tags = parse_traceability_tags(
        "# COVERS: USERMGMT:REQ-001..003, E2E-A008..A010 x\n",
        ".py",
        load_validator().get_default_config(),
    )
    assert tags["COVERS"][:3] == [
        ("USERMGMT", "REQ-001"),
        ("USERMGMT", "REQ-002"),
        ("USERMGMT", "REQ-003"),
    ], tags


def case_a_range_may_wrap_like_a_list():
    """A range on a comma-ended line continues on the next comment line."""
    findings = get_range_findings(
        "# IMPLEMENTS: USERMGMT:REQ-001,\n#   USERMGMT:REQ-002..003\n",
        "# COVERS: USERMGMT:REQ-001..003,\n#   USERMGMT:UT-001..003\n",
    )
    assert not [f for f in findings if f[0] != "INFO"], findings


def case_a_bad_range_is_a_tag_range_error_at_its_line():
    """An end below the start, a mixed prefix, a bare `..` and a huge span fail."""
    for tag in ("REQ-003..001", "REQ-001..UT-003", "REQ-001..", "REQ-001..5000"):
        findings = get_range_findings(
            "# SPEC: x\n# IMPLEMENTS: USERMGMT:%s\n" % tag,
            "# COVERS: USERMGMT:REQ-001..003, USERMGMT:UT-001..003\n",
        )
        errors = get_matching_findings(findings, severity="ERROR", check="tag-range")
        assert len(errors) == 1, (tag, findings)
        assert errors[0][3] == "src/users.py:2", (tag, errors)
        assert "REQ-001..005" in errors[0].fix, errors[0]


def case_every_id_in_a_range_is_checked():
    """A range over an undefined ID is a dangling tag; a gap is a coverage error."""
    findings = get_range_findings(
        "# IMPLEMENTS: USERMGMT:REQ-001..002, USERMGMT:REQ-004..005\n",
        "# COVERS: USERMGMT:REQ-001..003, USERMGMT:UT-001..003\n",
    )
    dangling = get_matching_findings(findings, check="dangling-tag")
    assert len(dangling) == 2, dangling
    assert has_finding(findings, check="trace-code", message="REQ-003"), findings
    assert not has_finding(findings, check="trace-code", message="REQ-002")


def case_a_file_without_a_spec_line_traces_like_one_with_it():
    """The key names the spec: a `SPEC:` line changes no finding."""
    source = "# IMPLEMENTS: USERMGMT:REQ-001..002\n"
    test = "# COVERS: USERMGMT:REQ-001..003, USERMGMT:UT-001..003\n"
    without = get_range_findings(source, test)
    with_line = get_range_findings(HEADER_LEAD + source, test)
    shaped = lambda items: sorted((f[0], f[1], f[2]) for f in items)
    assert shaped(without) == shaped(with_line), (without, with_line)
    assert has_finding(without, check="trace-code", message="REQ-003")


def case_an_invalid_range_reports_only_the_tag_range():
    """`REQ-005..004` is one `tag-range` ERROR, not also a dangling REQ-005."""
    findings = get_range_findings(
        "# IMPLEMENTS: USERMGMT:REQ-001..003, USERMGMT:REQ-005..004\n",
        "# COVERS: USERMGMT:REQ-001..003, USERMGMT:UT-001..003\n",
    )
    assert len(get_matching_findings(findings, check="tag-range")) == 1, findings
    assert not has_finding(findings, check="dangling-tag"), findings


def case_a_range_in_a_test_plan_req_cell_covers_each_requirement():
    """`| UT-001 | REQ-001..003 |` plans all three requirements."""
    findings = get_range_findings(
        "# IMPLEMENTS: USERMGMT:REQ-001..003\n",
        "# COVERS: USERMGMT:REQ-001..003, USERMGMT:UT-001\n",
        rows=("| UT-001 | REQ-001..003 |",),
    )
    assert not has_finding(findings, check="plan-coverage"), findings
    assert not [f for f in findings if f[0] in ("ERROR", "WARNING")], findings

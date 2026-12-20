"""The review verdict mapping: fixed rules, computed in Python, each one named."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-009, CLI:NFR-001

from __future__ import annotations

from typing import Dict, List, Tuple

from sdlc.checks.finding import CheckReport

VERDICT_APPROVE = "APPROVE"
VERDICT_COMMENT = "COMMENT"
VERDICT_REQUEST_CHANGES = "REQUEST CHANGES"

Reason = Tuple[str, str]


def compute_review_verdict(
    report: CheckReport,
    judgement_checks: List[Dict[str, str]],
    provenance: str,
) -> str:
    """Deterministically map deterministic + judgement outcomes to a review verdict."""
    return get_review_verdict(report, judgement_checks, provenance)[0]


def get_review_verdict(
    report: CheckReport,
    judgement_checks: List[Dict[str, str]],
    provenance: str,
) -> Tuple[str, List[Reason]]:
    """Return `(verdict, reasons)`; each reason is `(rule name, why it applied)`.

    The verdict is the first tier with a reason: blockers give REQUEST CHANGES,
    reservations give COMMENT, and only a clean independent review approves.
    """
    blockers = _get_blockers(report, judgement_checks)
    if blockers:
        return VERDICT_REQUEST_CHANGES, blockers
    reservations = _get_reservations(report, judgement_checks, provenance)
    if reservations:
        return VERDICT_COMMENT, reservations
    return VERDICT_APPROVE, [
        (
            "clean-independent-review",
            "no gate errors or warnings, every reviewer check passed, and the "
            "review ran in a fresh isolated session",
        )
    ]


def _get_blockers(
    report: CheckReport, judgement_checks: List[Dict[str, str]]
) -> List[Reason]:
    counts = report.get_counts()
    failed_gates = [gate.name for gate in report.command_gates if not gate.is_passing()]
    failed_checks = [
        str(item.get("name", "Check"))
        for item in judgement_checks
        if str(item.get("status", "")).upper() == "FAIL"
    ]
    blockers: List[Reason] = []
    if counts["errors"] > 0:
        blockers.append(
            ("gate-errors", "%d gate error(s) in the Findings table" % counts["errors"])
        )
    if failed_gates:
        blockers.append(("failed-command-gate", ", ".join(failed_gates)))
    if failed_checks:
        blockers.append(("failed-reviewer-check", ", ".join(failed_checks)))
    return blockers


def _get_reservations(
    report: CheckReport, judgement_checks: List[Dict[str, str]], provenance: str
) -> List[Reason]:
    warnings = report.get_counts()["warnings"]
    partial_checks = [
        str(item.get("name", "Check"))
        for item in judgement_checks
        if str(item.get("status", "")).upper() != "PASS"
    ]
    reservations: List[Reason] = []
    if warnings > 0:
        reservations.append(
            (
                "gate-warnings",
                "%d gate warning(s) in the Findings table; --strict fails on them"
                % warnings,
            )
        )
    if partial_checks:
        reservations.append(("partial-reviewer-check", ", ".join(partial_checks)))
    if not provenance.startswith("fresh-isolated"):
        reservations.append(
            (
                "not-independent-review",
                "provenance is `%s`; only a fresh isolated reviewer can APPROVE"
                % provenance,
            )
        )
    elif not judgement_checks:
        reservations.append(("no-reviewer-checks", "the reviewer returned no checks"))
    return reservations

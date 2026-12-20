"""Ratchet baseline enforcement (`.sdlc/ratchet.json`): counts may only shrink."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-006, CLI:NFR-001, GLOSS:REQ-005, EXTGATE:REQ-006, FIX:REQ-007

from __future__ import annotations

import collections
import json
from pathlib import Path
from typing import AbstractSet, Dict, List, Optional, Tuple

from sdlc.checks.finding import CheckReport, Finding, WARNING

RATCHET_RELATIVE_PATH = ".sdlc/ratchet.json"
RATCHETABLE_CHECKS = frozenset(
    {
        "file-length",
        "test-file-length",
        "line-length",
        "doc-line-citation",
        "file-size-bytes",
        "function-length",
        "file-requirements",
        "dir-fanout",
        "flat-prefix-cluster",
        "import-proximity",
        "path-stutter",
        "test-mirror",
        "spec-size",
        "doc-length",
        "decl-order",
        "layout-dependency",
        "layer-dependency",
        "import-cycle",
        "complexity-cyclomatic",
        "complexity-cognitive",
        "complexity-nesting",
        "complexity-params",
        "complexity-bool-param",
        "comment-restating",
        "comment-density",
        "comment-excuse",
        "naming-file-stem",
        "naming-denied",
        "naming-length",
        "naming-contraction",
        "naming-bool-prefix",
        "naming-action-prefix",
        "naming-context-dup",
        "naming-glossary",
        "naming-variable",
        "naming-casing",
        "naming-verb-synonym",
        "lizard-complexity",
        "semgrep",
    }
)


def load_ratchet_baseline(root: Path) -> Tuple[Optional[Dict[str, int]], List[str]]:
    """Read `.sdlc/ratchet.json` if present, returning `(counts, errors)`."""
    ratchet_path = root / RATCHET_RELATIVE_PATH
    if not ratchet_path.is_file():
        return None, []
    try:
        raw = json.loads(ratchet_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return None, ["Cannot read %s: %s" % (RATCHET_RELATIVE_PATH, error)]
    if not isinstance(raw, dict):
        return None, ["%s must contain a JSON object." % RATCHET_RELATIVE_PATH]
    counts_raw = raw.get("counts", raw)
    if not isinstance(counts_raw, dict):
        return None, ["%s 'counts' must be a JSON object." % RATCHET_RELATIVE_PATH]
    baseline: Dict[str, int] = {}
    errors: List[str] = []
    for key, value in counts_raw.items():
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            errors.append(
                "%s['%s'] must be a non-negative integer."
                % (RATCHET_RELATIVE_PATH, key)
            )
            continue
        baseline[str(key)] = value
    return baseline, errors


def apply_ratchet(
    root: Path,
    report: CheckReport,
    partial_checks: Optional[AbstractSet[str]] = None,
    tight: bool = False,
) -> None:
    """Suppress ratcheted warnings at/below baseline; error on any regression."""
    baseline, errors = load_ratchet_baseline(root)
    for error in errors:
        report.add_error(
            "ratchet-config",
            error,
            RATCHET_RELATIVE_PATH,
            "repair .sdlc/ratchet.json, or rewrite it with `sdlc ratchet update`",
        )
    if baseline is None:
        return
    counts = get_ratchetable_counts(report)
    suppressed_checks = set()
    skipped_improvements = partial_checks or frozenset()
    for check_name in sorted(set(counts) | set(baseline)):
        if _should_suppress_check(
            check_name,
            counts.get(check_name, 0),
            baseline.get(check_name, 0),
            check_name in skipped_improvements,
            tight,
            report,
        ):
            suppressed_checks.add(check_name)
    report.findings = [
        finding
        for finding in report.findings
        if not (finding.severity == WARNING and finding.check in suppressed_checks)
    ]


def write_ratchet_baseline(root: Path, report: CheckReport) -> Dict[str, int]:
    """Persist current ratchetable warning counts into `.sdlc/ratchet.json`."""
    counts = get_ratchetable_counts(report)
    payload = {
        "counts": {
            key: counts.get(key, 0)
            for key in sorted(RATCHETABLE_CHECKS)
            if counts.get(key, 0) > 0
        }
    }
    ratchet_path = root / RATCHET_RELATIVE_PATH
    ratchet_path.parent.mkdir(parents=True, exist_ok=True)
    ratchet_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload["counts"]


def get_ratchetable_counts(report: CheckReport) -> Dict[str, int]:
    """Count current WARNING findings per ratchetable check id."""
    counts = collections.Counter()  # type: collections.Counter[str]
    for finding in report.findings:
        if finding.severity == WARNING and finding.check in RATCHETABLE_CHECKS:
            counts[finding.check] += 1
    return dict(counts)


def _should_suppress_check(
    check_name: str,
    current: int,
    allowed: int,
    is_partial: bool,
    tight: bool,
    report: CheckReport,
) -> bool:
    """Record regression or baseline status for one check; return True to suppress warnings."""
    if current > allowed:
        report.add_error(
            "ratchet-regression",
            "%s regressed from baseline %d to %d (+%d)."
            % (check_name, allowed, current, current - allowed),
            RATCHET_RELATIVE_PATH,
            "`sdlc check --verbose` lists the new %s violations; fix them, or add "
            "each path to the matching opinions.<section>.allow in "
            ".sdlc/config.json with a reason" % check_name,
        )
        return False
    if current > 0:
        report.add_info(
            "ratchet-baseline",
            "%s held at %d/%d baseline." % (check_name, current, allowed),
            RATCHET_RELATIVE_PATH,
        )
        if current < allowed and not is_partial:
            _report_ratchet_improvement(check_name, allowed, current, tight, report)
        return True
    if allowed > 0 and not is_partial:
        _report_ratchet_improvement(check_name, allowed, 0, tight, report)
    return False


def _report_ratchet_improvement(
    check_name: str, allowed: int, current: int, tight: bool, report: CheckReport
) -> None:
    msg = "%s dropped from %d to %d — run `sdlc ratchet update` to lock it in." % (
        check_name,
        allowed,
        current,
    )
    if tight:
        report.add_warning(
            "ratchet-loose", msg, RATCHET_RELATIVE_PATH, "run `sdlc ratchet update`"
        )
    else:
        report.add_info("ratchet-improved", msg, RATCHET_RELATIVE_PATH)

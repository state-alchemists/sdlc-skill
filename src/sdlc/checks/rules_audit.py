"""Audit `.sdlc/rules.md` for prose-only rules that lack automated enforcement."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-005, CLI:NFR-001

from __future__ import annotations

import re
from pathlib import Path

from sdlc.artifacts.rules import ProjectRule, parse_rules_file
from sdlc.checks.finding import CheckReport

AUTOMATED_ENFORCEMENT_PATTERN = re.compile(
    r"(`[^`]+`|\b(?:ci|test|tests|lint|linter|checker|check_|script|scripts|bin/|"
    r"ruff|eslint|golangci|mypy|pyright|tsc|pytest|checkstyle|semgrep|"
    r"import-linter|dependency-cruiser|compiler|type\s+check|sdlc|"
    r"run_checkers)\b|\.py\b|\.sh\b)",
    re.IGNORECASE,
)
PROSE_ONLY_PATTERN = re.compile(
    r"\b(?:review|manual|checklist|human|none)\b", re.IGNORECASE
)


def check_rules_enforcement(root: Path, report: CheckReport) -> None:
    """Emit `rule-prose-only` INFO for non-sentinel rules enforced only by review."""
    rules_path = root / ".sdlc" / "rules.md"
    for rule in parse_rules_file(rules_path):
        if _is_sentinel_rule(rule):
            continue
        if is_prose_only_enforcement(rule.enforcement):
            report.add_info(
                "rule-prose-only",
                "%s (%s) is enforced by review/prose only; consider a linter rule, "
                "type constraint, or /sdlc-map maintain-mode checker."
                % (rule.rule_id, rule.title or "untitled"),
                ".sdlc/rules.md:%d" % rule.line_number,
            )


def is_prose_only_enforcement(enforcement_text: str) -> bool:
    """Whether an Enforcement cell describes manual review with no automated gate."""
    cleaned = enforcement_text.strip()
    if not cleaned:
        return True
    if AUTOMATED_ENFORCEMENT_PATTERN.search(cleaned):
        return False
    return bool(PROSE_ONLY_PATTERN.search(cleaned))


def _is_sentinel_rule(rule: ProjectRule) -> bool:
    return rule.rule_id == "RULE-999" or rule.category.strip().lower() == "process"

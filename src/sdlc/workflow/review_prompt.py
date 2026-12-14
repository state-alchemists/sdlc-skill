"""Review prompt assembly and report rendering for spec-mode and zero-artifact diff mode."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-009, CLI:NFR-001

from __future__ import annotations

import datetime
import json
import re
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from sdlc.checks.finding import CheckReport
from sdlc.config.bootstrap import detect_canonical_languages
from sdlc.config.loader import get_bundled_assets_root

MAX_DIFF_CHARS = 12000
MAX_GUIDE_CHARS = 3500
JSON_FENCE_PATTERN = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)


def build_review_prompt(
    root: Path,
    slug: Optional[str],
    docs_root: str,
    report: CheckReport,
    diff_ref: Optional[str] = None,
    only_paths: Optional[Sequence[str]] = None,
) -> str:
    """Build the isolated review prompt for either spec-driven or zero-artifact diff mode."""
    evidence_json = json.dumps(report.to_dict(strict=True), indent=2)
    languages = detect_canonical_languages(root)
    if slug:
        return _build_spec_review_prompt(
            root, slug, docs_root, languages, evidence_json
        )
    return _build_diff_review_prompt(
        root, languages, evidence_json, diff_ref=diff_ref, only_paths=only_paths
    )


def render_review_report_markdown(
    target_label: str,
    provenance: str,
    verdict: str,
    report: CheckReport,
    judgement_checks: List[Dict[str, str]],
    judgement_findings: List[Dict[str, str]],
    mode: str = "spec",
) -> str:
    """Render a structured Markdown review report carrying verification evidence."""
    lines = ["# Review Report: %s" % target_label, ""]
    lines.extend(_render_evidence(target_label, provenance, report, mode))
    lines.extend(_render_compliance(judgement_checks, mode))
    lines.extend(_render_findings(judgement_findings))
    lines.extend(["", "## Verdict", "- **%s**" % verdict, ""])
    return "\n".join(lines)


def parse_reviewer_json(output: str) -> Dict[str, List[Dict[str, str]]]:
    """Extract structured checks and findings JSON from reviewer output."""
    text = output.strip()
    if not text:
        return {"checks": [], "findings": []}
    candidates = [text]
    fenced = JSON_FENCE_PATTERN.search(text)
    if fenced:
        candidates.insert(0, fenced.group(1))
    for candidate in candidates:
        try:
            data = json.loads(candidate)
        except ValueError:
            continue
        if isinstance(data, dict):
            checks = data.get("checks", [])
            findings = data.get("findings", [])
            return {
                "checks": [c for c in checks if isinstance(c, dict)],
                "findings": [f for f in findings if isinstance(f, dict)],
            }
    return {"checks": [], "findings": []}


def write_review_report_file(root: Path, slug: str, markdown: str) -> str:
    """Write `.sdlc/reviews/<slug>/report-<ts>.md` and return its repo-relative path."""
    timestamp = datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H-%M-%SZ"
    )
    report_dir = root / ".sdlc" / "reviews" / slug
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / ("report-%s.md" % timestamp)).write_text(markdown, encoding="utf-8")
    return ".sdlc/reviews/%s/report-%s.md" % (slug, timestamp)


def _build_spec_review_prompt(
    root: Path,
    slug: str,
    docs_root: str,
    languages: List[str],
    evidence_json: str,
) -> str:
    rules_path = root / ".sdlc" / "rules.md"
    rules_text = (
        rules_path.read_text(encoding="utf-8").strip()
        if rules_path.is_file()
        else "No rules file present."
    )
    guides = _load_language_guides_summary(languages)
    return "\n".join(
        [
            'Review feature "%s" against its spec. You are read-only.' % slug,
            "READ: .sdlc/specs/%s/spec.md, %s/architecture.md, .sdlc/CONVENTIONS.md § Code shape"
            % (slug, docs_root),
            "",
            "PROJECT RULES (.sdlc/rules.md):",
            rules_text,
            "",
            guides,
            "DETERMINISTIC VERIFICATION EVIDENCE (already executed):",
            evidence_json,
            "",
            _get_json_response_contract(),
            "Cover: Correctness, Security (OWASP), Language Best Practices, Entity Fidelity, "
            "ADR Compliance, Rules Compliance, Test Coverage, Code Shape "
            "(S-I-D + A/HC/LC naming, complexity, proximity, public-above-private, no restating comments).",
        ]
    )


def _build_diff_review_prompt(
    root: Path,
    languages: List[str],
    evidence_json: str,
    diff_ref: Optional[str],
    only_paths: Optional[Sequence[str]],
) -> str:
    scope_desc = _describe_scope(diff_ref, only_paths)
    project_guide = _read_project_guide(root)
    diff_excerpt = _read_git_diff(root, diff_ref, only_paths)
    guides = _load_language_guides_summary(languages)
    return "\n".join(
        [
            "Review changes (%s). No .sdlc/ spec is required. You are read-only."
            % scope_desc,
            "",
            project_guide,
            guides,
            "GIT DIFF EXCERPT:",
            diff_excerpt
            or "(no git diff available; inspect the target files directly)",
            "",
            "DETERMINISTIC VERIFICATION EVIDENCE (already executed):",
            evidence_json,
            "",
            _get_json_response_contract(),
            "Cover: Correctness, Security (OWASP Top 10), Language Best Practices & Idioms, "
            "Code Shape (lines, file size, complexity, directory proximity, S-I-D + A/HC/LC naming), "
            "Test Quality. For each systemic finding nominate a concrete gate_candidate "
            "(config opinion toggle, linter rule, semgrep rule, or PLANT checker).",
        ]
    )


def _get_json_response_contract() -> str:
    return (
        'Return ONLY a JSON object: {"checks": [{"name": "...", "status": "PASS|FAIL|PARTIAL", '
        '"notes": "file:line evidence"}], "findings": [{"severity": "CRITICAL|HIGH|MEDIUM|LOW", '
        '"file": "...", "issue": "...", "consequence": "...", "how_to_detect": "...", '
        '"gate_candidate": "config toggle / linter / checker or none"}]}'
    )


def _load_language_guides_summary(languages: List[str]) -> str:
    if not languages:
        return ""
    lang_dir = get_bundled_assets_root() / "languages"
    chunks: List[str] = []
    for lang in languages[:3]:
        guide_name = "typescript.md" if lang == "javascript" else "%s.md" % lang
        path = lang_dir / guide_name
        if path.is_file():
            text = path.read_text(encoding="utf-8", errors="replace").strip()
            chunks.append(text[:MAX_GUIDE_CHARS])
    if not chunks:
        return ""
    return "LANGUAGE BEST PRACTICES:\n" + "\n\n".join(chunks) + "\n"


def _read_project_guide(root: Path) -> str:
    for name in ("AGENTS.md", "CLAUDE.md", ".sdlc/rules.md"):
        path = root / name
        if path.is_file():
            text = path.read_text(encoding="utf-8", errors="replace").strip()
            return "PROJECT GUIDE (%s):\n%s\n" % (name, text[:3000])
    return ""


def _read_git_diff(
    root: Path, diff_ref: Optional[str], only_paths: Optional[Sequence[str]]
) -> str:
    if not (root / ".git").exists():
        return ""
    cmd = ["git", "diff", diff_ref or "HEAD"]
    if only_paths:
        cmd.append("--")
        cmd.extend(only_paths)
    completed = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True)
    if completed.returncode != 0:
        return ""
    text = completed.stdout.strip()
    if len(text) > MAX_DIFF_CHARS:
        return text[:MAX_DIFF_CHARS] + "\n... (diff truncated)"
    return text


def _describe_scope(
    diff_ref: Optional[str], only_paths: Optional[Sequence[str]]
) -> str:
    parts: List[str] = []
    if diff_ref:
        parts.append("diff=%s" % diff_ref)
    if only_paths:
        parts.append("paths=%s" % ", ".join(only_paths))
    return ", ".join(parts) or "working tree"


def _render_evidence(
    target_label: str, provenance: str, report: CheckReport, mode: str
) -> List[str]:
    counts = report.get_counts()
    cmd = (
        "sdlc check --feature %s --strict" % target_label
        if mode == "spec"
        else "sdlc check --strict"
    )
    lines = [
        "## Review Context",
        "Mode: `%s`. Provenance: `%s`. Verdict computed deterministically in Python."
        % (mode, provenance),
        "",
        "## Verification Evidence",
        "| Gate | Command | Result |",
        "|------|---------|--------|",
        "| Deterministic checks | `%s` | %d errors, %d warnings, %d info |"
        % (cmd, counts["errors"], counts["warnings"], counts["info"]),
    ]
    for gate in report.command_gates:
        status = "PASS" if gate.is_passing() else "FAIL (exit %d)" % gate.exit_code
        lines.append("| %s | `%s` | %s |" % (gate.name, gate.command, status))
    return lines


def _render_compliance(judgement_checks: List[Dict[str, str]], mode: str) -> List[str]:
    heading = "## Spec Compliance" if mode == "spec" else "## Review Checks"
    lines = ["", heading, "| Check | Status | Notes |", "|-------|--------|-------|"]
    for item in judgement_checks:
        lines.append(
            "| %s | %s | %s |"
            % (
                item.get("name", "Check"),
                item.get("status", "PARTIAL"),
                item.get("notes", ""),
            )
        )
    return lines


def _render_findings(judgement_findings: List[Dict[str, str]]) -> List[str]:
    lines = [
        "",
        "## Findings",
        "| Severity | File | Issue | If you merge this | How you would find out | Gate candidate |",
        "|----------|------|-------|-------------------|------------------------|----------------|",
    ]
    for item in judgement_findings:
        lines.append(
            "| %s | %s | %s | %s | %s | %s |"
            % (
                item.get("severity", "MEDIUM"),
                item.get("file", ""),
                item.get("issue", ""),
                item.get("consequence", ""),
                item.get("how_to_detect", ""),
                item.get("gate_candidate", "none"),
            )
        )
    return lines

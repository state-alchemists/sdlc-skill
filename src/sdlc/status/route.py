"""The State table: which states match, in what order, and the one next step."""

# SPEC: .sdlc/specs/project-status/spec.md
# IMPLEMENTS: STATUS:REQ-001, STATUS:REQ-002

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sdlc.checks.finding import CheckReport
from sdlc.checks.runner import run_checks
from sdlc.checks.shape.files import collect_project_files
from sdlc.checks.traceability import TraceabilityContext, run_traceability_check
from sdlc.config.loader import load_engine_config
from sdlc.spec_status import STATUS_DRAFT
from sdlc.status.facts import collect_facts, get_project_specs
from sdlc.status.foreign import find_foreign_layouts

STATUS_VERSION = 1
MAX_THEN_ENTRIES = 3
STATE_ORDER = (
    "foreign",
    "empty",
    "untraced",
    "scaffolded",
    "drafted",
    "approved",
    "partial",
    "green",
)
# Section anchors of CONVENTIONS.md, GitHub style, that the next skill needs.
READ_BY_STATE = {
    "foreign": ["legacy-layout"],
    "empty": ["artifact-paths"],
    "untraced": ["legacy-layout"],
    "scaffolded": ["dates--approval-tiers", "feature-slugs-ears--ids"],
    "drafted": ["feature-slugs-ears--ids"],
    "approved": ["code-shape"],
    "partial": ["code-shape"],
    "green": ["review-independence"],
}
FOREIGN_NOUNS = {
    "kiro": "Kiro spec",
    "speckit": "Spec Kit spec",
    "openspec": "OpenSpec spec",
    "sdlc-legacy": "legacy SDLC path",
}
# A step is (skill, args, why).
Step = Tuple[str, List[str], str]


def get_project_status(root: Path) -> Tuple[Dict[str, Any], Dict[str, Dict[str, Any]]]:
    """Return the `sdlc status` payload (no `feature` key) and the SDLC specs by slug."""
    engine_config, _ = load_engine_config(root)
    context = run_traceability_check(root, CheckReport(), raw_config=engine_config.raw)
    foreign = find_foreign_layouts(str(root), context.validator_config)
    specs = get_project_specs(root, context, foreign)
    facts = collect_facts(root, context, specs, foreign)
    steps_by_state = _find_states(root, context, specs, facts)
    return _build_payload(steps_by_state, facts), specs


def format_count(count: int, noun: str) -> str:
    """Render `1 test file` or `2 test files`."""
    return "%d %s%s" % (count, noun, "" if count == 1 else "s")


def format_step(skill: str, args: List[str]) -> str:
    """Render a step as the `skill args` text used in `then`."""
    return " ".join([skill] + args)


def _build_payload(
    steps_by_state: Dict[str, List[Step]], facts: Dict[str, Any]
) -> Dict[str, Any]:
    """Pick `next` from the highest-precedence step and list the others in `then`."""
    states = [state for state in STATE_ORDER if state in steps_by_state]
    ordered = [(state, step) for state in states for step in steps_by_state[state]]
    next_object: Optional[Dict[str, Any]] = None
    read: List[str] = []
    then: List[str] = []
    if ordered:
        first_state, (skill, args, why) = ordered[0]
        next_object = {"skill": skill, "args": args, "why": why}
        read = ["CONVENTIONS.md#%s" % anchor for anchor in READ_BY_STATE[first_state]]
        for _, (other_skill, other_args, _) in ordered[1:]:
            text = format_step(other_skill, other_args)
            if text != format_step(skill, args) and text not in then:
                then.append(text)
    return {
        "version": STATUS_VERSION,
        "state": states,
        "facts": facts,
        "next": next_object,
        "then": then[:MAX_THEN_ENTRIES],
        "read": read,
    }


def _find_states(
    root: Path,
    context: TraceabilityContext,
    specs: Dict[str, Dict[str, Any]],
    facts: Dict[str, Any],
) -> Dict[str, List[Step]]:
    """Return the steps of every matching state, keyed by state name.

    A state can match with no step (`green` on a clean tree: nothing is due).
    """
    steps: Dict[str, List[Step]] = {}
    _find_layout_states(root, facts, specs, steps)
    drafts = sorted(slug for slug, s in specs.items() if s["status"] == STATUS_DRAFT)
    for slug in drafts:
        why = "Spec '%s' is a draft waiting for approval." % slug
        steps.setdefault("drafted", []).append(("sdlc-spec", [slug], why))
    _find_code_states(root, context, specs, drafts, steps)
    # green matches alone: any other state already says what is left to do.
    if not steps and _is_check_clean(root):
        steps["green"] = _get_review_steps(root)
    return steps


def _find_layout_states(
    root: Path,
    facts: Dict[str, Any],
    specs: Dict[str, Dict[str, Any]],
    steps: Dict[str, List[Step]],
) -> None:
    """Match foreign, empty, untraced and scaffolded: the states before any spec."""
    has_config = (root / ".sdlc" / "config.json").is_file()
    if facts["foreign"]:
        steps["foreign"] = [_get_foreign_step(root, facts["foreign"])]
    if facts["source"] == 0 and not has_config and not specs and not facts["foreign"]:
        steps["empty"] = [("sdlc-init", [], "No source and no .sdlc/ here yet.")]
    if facts["source"] > 0 and not specs:
        skill = "sdlc-adopt" if has_config else "sdlc-init"
        why = "Source files exist and no spec traces them."
        steps["untraced"] = [(skill, [], why)]
    if has_config and not specs and facts["source"] == 0:
        has_brief = (root / ".sdlc" / "requirements" / "problem-brief.md").is_file()
        steps["scaffolded"] = [
            (
                ("sdlc-spec", [], "The problem brief exists; no spec yet.")
                if has_brief
                else ("sdlc-plan", [], "Scaffolded, but there is no problem brief yet.")
            )
        ]


def _get_foreign_step(root: Path, foreign: List[Dict[str, str]]) -> Step:
    """Return init when nothing is scaffolded, else adopt; the reason names each kind."""
    is_scaffolded = (root / ".sdlc" / "templates").is_dir()
    verb = "lives" if len(foreign) == 1 else "live"
    why = "%s %s outside .sdlc/" % (_describe_foreign(foreign), verb)
    if is_scaffolded:
        return ("sdlc-adopt", [], why + ".")
    return ("sdlc-init", [], why + " and nothing is scaffolded.")


def _describe_foreign(foreign: List[Dict[str, str]]) -> str:
    """Count the foreign locations by kind: `1 Kiro spec and 2 legacy SDLC paths`."""
    parts = []
    for kind, noun in FOREIGN_NOUNS.items():
        count = sum(1 for item in foreign if item["kind"] == kind)
        if count:
            parts.append(format_count(count, noun))
    return (
        " and ".join([", ".join(parts[:-1])] + parts[-1:])
        if len(parts) > 1
        else parts[0]
    )


def _find_code_states(
    root: Path,
    context: TraceabilityContext,
    specs: Dict[str, Dict[str, Any]],
    drafts: List[str],
    steps: Dict[str, List[Step]],
) -> None:
    """Match approved (no code yet) and partial (code, but errors) per spec."""
    implemented_keys = {
        tag.feature_key for tag in context.tags if tag.kind == "IMPLEMENTS"
    }
    for slug in sorted(specs):
        if slug in drafts or not _has_code_to_trace(specs[slug]):
            continue
        if specs[slug]["feature_key"] not in implemented_keys:
            untagged = _count_untagged_source(root, context, specs[slug])
            steps.setdefault("approved", []).append(_get_approved_step(slug, untagged))
        elif _count_feature_errors(root, slug):
            why = "Spec '%s' has code, but its checks report errors." % slug
            steps.setdefault("partial", []).append(("sdlc-implement", [slug], why))


def _get_approved_step(slug: str, untagged: int) -> Step:
    """Tag code that already exists; implement only when there is none."""
    if untagged:
        why = "Spec '%s' is approved and %s it may cover carry no IMPLEMENTS: tag." % (
            slug,
            format_count(untagged, "source file"),
        )
        return ("sdlc-adopt", [], why)
    return (
        "sdlc-implement",
        [slug],
        "Spec '%s' is approved and has no code yet." % slug,
    )


def _count_untagged_source(
    root: Path, context: TraceabilityContext, spec: Dict[str, Any]
) -> int:
    """Count untagged source files under the spec's Code Layout, or anywhere without one."""
    tagged = {tag.relative_path for tag in context.tags if tag.kind == "IMPLEMENTS"}
    prefixes = [path.rstrip("/") for path in spec["layout_paths"]]
    return sum(
        1
        for path, role in collect_project_files(root, context)
        if role == "source"
        and path not in tagged
        and (
            not prefixes or any(path == p or path.startswith(p + "/") for p in prefixes)
        )
    )


def _has_code_to_trace(spec: Dict[str, Any]) -> bool:
    """True when some requirement of the spec can carry an `IMPLEMENTS:` tag.

    A spec whose requirements are all validated outside code (the skill
    prompts, the templates) can never have one, so it is never waiting for code.
    """
    exempt = spec["outside_code_nfrs"] | spec["outside_code_requirements"]
    return any(requirement_id not in exempt for requirement_id in spec["active_ids"])


def _count_feature_errors(root: Path, slug: str) -> int:
    """Run the check engine for one feature, without map checkers or external gates.

    A crash inside the engine counts as an error: status still answers (REQ-009)
    and routes to fixing the feature, where `sdlc check` shows the traceback.
    """
    try:
        report = run_checks(
            root, only_feature=slug, with_map_checkers=False, with_external_gates=False
        )
    except Exception:  # noqa: BLE001 - status must exit 0 in every state
        return 1
    return report.get_counts()["errors"]


def _is_check_clean(root: Path) -> bool:
    """True when `check --strict` (no tests, no map checkers, no gates) is clean."""
    try:
        report = run_checks(root, with_map_checkers=False, with_external_gates=False)
    except Exception:  # noqa: BLE001 - a crashing gate is not a clean one
        return False
    counts = report.get_counts()
    return counts["errors"] == 0 and counts["warnings"] == 0


def _get_review_steps(root: Path) -> List[Step]:
    """Return the review step when the tree has uncommitted changes, else none.

    No argument: with none, review reads the uncommitted changes themselves.
    """
    if not _has_uncommitted_changes(root):
        return []
    why = "All checks are clean and the uncommitted changes are not reviewed yet."
    return [("sdlc-review", [], why)]


def _has_uncommitted_changes(root: Path) -> bool:
    """True when `git status --porcelain` lists anything; False outside a repo."""
    try:
        completed = subprocess.run(
            ["git", "--no-optional-locks", "status", "--porcelain"],
            cwd=str(root),
            capture_output=True,
            text=True,
        )
    except OSError:
        return False
    return completed.returncode == 0 and bool(completed.stdout.strip())

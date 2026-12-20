"""`sdlc adopt survey`: which subsystems to adopt, and in what order. Read-only."""

# SPEC: .sdlc/specs/adopt-import/spec.md
# IMPLEMENTS: IMPORT:REQ-001, IMPORT:REQ-002

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

from sdlc.artifacts.symbols import parse_file_symbols
from sdlc.checks.finding import CheckReport
from sdlc.checks.layers import build_internal_import_graph
from sdlc.checks.shape.files import collect_project_files, count_lines
from sdlc.checks.traceability import run_traceability_check
from sdlc.config.loader import load_engine_config

SOURCE_ROOT_NAMES = frozenset({"src", "lib", "app", "source", "pkg", "internal"})
ROOT_SUBSYSTEM = "(project root)"


def build_survey(root: Path) -> Dict[str, Any]:
    """Return the subsystems, most depended-upon first, and the one next step."""
    engine_config, _ = load_engine_config(root)
    context = run_traceability_check(root, CheckReport(), raw_config=engine_config.raw)
    sources = [
        path for path, role in collect_project_files(root, context) if role == "source"
    ]
    symbols = {
        path: parse_file_symbols(root / path, scope_nested=True) for path in sources
    }
    graph = build_internal_import_graph(sources, symbols)
    tagged = {
        tag.relative_path
        for tag in context.tags
        if tag.kind == "IMPLEMENTS" and tag.role == "source"
    }
    inbound = _count_inbound(graph)
    subsystems = [
        {
            "path": name,
            "files": len(paths),
            "lines": sum(count_lines(root / path) or 0 for path in paths),
            "tagged": sum(1 for path in paths if path in tagged),
            "inbound": inbound.get(name, 0),
        }
        for name, paths in _group_by_subsystem(sources).items()
    ]
    subsystems.sort(key=lambda item: (-item["inbound"], item["lines"], item["path"]))
    return {"subsystems": subsystems, "next": _build_next_step(subsystems)}


def get_subsystem_name(path: str) -> str:
    """Name the subsystem of a source path: the top-level directory under a source root."""
    parts = path.split("/")
    if len(parts) == 1:
        return ROOT_SUBSYSTEM
    if parts[0] in SOURCE_ROOT_NAMES and len(parts) > 2:
        return "%s/%s" % (parts[0], parts[1])
    return parts[0]


def _group_by_subsystem(sources: List[str]) -> Dict[str, List[str]]:
    groups: Dict[str, List[str]] = {}
    for path in sources:
        groups.setdefault(get_subsystem_name(path), []).append(path)
    return groups


def _count_inbound(graph: Dict[str, Set[str]]) -> Dict[str, int]:
    """Count the files of other subsystems that import each subsystem."""
    importers: Set[Tuple[str, str]] = set()
    for path, targets in graph.items():
        for target in targets:
            if get_subsystem_name(target) != get_subsystem_name(path):
                importers.add((path, get_subsystem_name(target)))
    counts: Dict[str, int] = {}
    for _, subsystem in importers:
        counts[subsystem] = counts.get(subsystem, 0) + 1
    return counts


def _build_next_step(subsystems: List[Dict[str, Any]]) -> Any:
    """Name the first subsystem still to adopt, in `sdlc status --next` terms."""
    untagged = [item for item in subsystems if item["tagged"] < item["files"]]
    if not untagged:
        return None
    first = untagged[0]
    if first["inbound"]:
        why = (
            "%s is imported by %d file%s elsewhere, so what it promises is relied on."
            % (
                first["path"],
                first["inbound"],
                "" if first["inbound"] == 1 else "s",
            )
        )
    else:
        why = "%s is the smallest subsystem nothing else imports." % first["path"]
    return {"skill": "sdlc-adopt", "args": [first["path"]], "why": why}

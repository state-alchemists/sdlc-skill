"""`sdlc adopt survey`: which subsystems to adopt, and in what order. Read-only."""

# SPEC: .sdlc/specs/adopt-import/spec.md
# IMPLEMENTS: IMPORT:REQ-001, IMPORT:REQ-002

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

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
        path
        for path, role in collect_project_files(root, context)
        if role == "source" and not _is_hidden(path)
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
    name_of = _build_namer(sources)
    inbound = _count_inbound(graph, name_of)
    subsystems = [
        {
            "path": name,
            "files": len(paths),
            "lines": sum(count_lines(root / path) or 0 for path in paths),
            "tagged": sum(1 for path in paths if path in tagged),
            "inbound": inbound.get(name, 0),
        }
        for name, paths in _group_by_subsystem(sources, name_of).items()
    ]
    subsystems.sort(key=lambda item: (-item["inbound"], item["lines"], item["path"]))
    return {"subsystems": subsystems, "next": _build_next_step(subsystems)}


def _is_hidden(path: str) -> bool:
    return any(part.startswith(".") for part in path.split("/"))


def _build_namer(sources: List[str]) -> Callable[[str], Optional[str]]:
    """Return a function naming the subsystem of a source path, or None for none.

    A top-level directory is a subsystem. A source root (`src`, `lib`, ...) and
    a directory whose code lies in one subdirectory only give way to their
    subdirectory, repeatedly, so `src/myapp/{core,api}` is two subsystems. An
    `__init__.py` directly in such a directory holds no behaviour and has none.
    """
    children: Dict[str, Set[str]] = {}
    direct: Dict[str, Set[str]] = {}
    for path in sources:
        parts = path.split("/")
        for depth in range(1, len(parts)):
            parent = "/".join(parts[: depth - 1])
            children.setdefault(parent, set()).add("/".join(parts[:depth]))
        direct.setdefault("/".join(parts[:-1]), set()).add(parts[-1])

    def is_lone(directory: str) -> bool:
        own = direct.get(directory, set()) - {"__init__.py"}
        return len(children.get(directory, ())) == 1 and not own

    def name_of(path: str) -> Optional[str]:
        parts = path.split("/")
        if len(parts) == 1:
            return ROOT_SUBSYSTEM
        top = parts[0]
        if not (top in SOURCE_ROOT_NAMES or is_lone(top)):
            return top
        container = top
        while is_lone(container):
            (container,) = children[container]
        if len(parts) - 1 == len(container.split("/")):
            return None if parts[-1] == "__init__.py" else container
        return "/".join(parts[: len(container.split("/")) + 1])

    return name_of


def _group_by_subsystem(
    sources: List[str], name_of: Callable[[str], Optional[str]]
) -> Dict[str, List[str]]:
    groups: Dict[str, List[str]] = {}
    for path in sources:
        name = name_of(path)
        if name is not None:
            groups.setdefault(name, []).append(path)
    return groups


def _count_inbound(
    graph: Dict[str, Set[str]], name_of: Callable[[str], Optional[str]]
) -> Dict[str, int]:
    """Count the files of other subsystems that import each subsystem."""
    importers: Set[Tuple[str, str]] = set()
    for path, targets in graph.items():
        for target in targets:
            source_name, target_name = name_of(path), name_of(target)
            if target_name is not None and source_name != target_name:
                importers.add((path, target_name))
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

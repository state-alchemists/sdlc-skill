"""Multi-language internal import resolution for cycle, layer, and proximity checks."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-004, CLI:NFR-001

from __future__ import annotations

import collections
import os
from typing import Dict, List, Tuple


def build_module_index(
    source_files: List[str],
) -> Tuple[Dict[str, str], Dict[str, List[str]]]:
    """Index source files by POSIX stem, dotted module path, and directory."""
    index: Dict[str, str] = {}
    dir_files: Dict[str, List[str]] = collections.defaultdict(list)
    for rel in source_files:
        norm = rel.replace("\\", "/")
        stem = os.path.splitext(norm)[0]
        dir_files[os.path.dirname(norm)].append(norm)
        index[norm] = norm
        index[stem] = norm
        if stem.endswith("/__init__") or stem.endswith("/mod"):
            pkg = os.path.dirname(stem)
            index[pkg] = norm
            index[pkg.replace("/", ".")] = norm
        dotted = stem.replace("/", ".")
        index[dotted] = norm
        for prefix in ("src.", "src.main.java.", "src.main.kotlin."):
            if dotted.startswith(prefix):
                short = dotted[len(prefix) :]
                index[short] = norm
                if short.endswith(".__init__"):
                    index[short[: -len(".__init__")]] = norm
    return index, dir_files


def resolve_internal_imports(
    src_rel: str,
    raw_import: str,
    language: str,
    module_index: Dict[str, str],
    dir_files: Dict[str, List[str]],
) -> List[str]:
    """Resolve `raw_import` from `src_rel` into repo-relative source paths."""
    if language == "python":
        target = module_index.get(raw_import)
        return [target] if target else []
    if language == "js_ts":
        return _resolve_js_import(src_rel, raw_import, module_index)
    if language == "go":
        return _resolve_go_import(raw_import, dir_files)
    if language == "rust":
        return _resolve_rust_import(src_rel, raw_import, module_index)
    if language == "java_cs":
        target = module_index.get(raw_import.rstrip(".*"))
        return [target] if target else []
    return []


def _resolve_js_import(
    src_rel: str, raw_import: str, module_index: Dict[str, str]
) -> List[str]:
    if raw_import.startswith("."):
        joined = os.path.normpath(
            os.path.join(os.path.dirname(src_rel), raw_import)
        ).replace("\\", "/")
        candidates = (joined, joined + "/index")
    elif raw_import.startswith(("@/", "~/")):
        tail = raw_import[2:]
        candidates = ("src/" + tail, "src/" + tail + "/index", tail, tail + "/index")
    else:
        return []
    for candidate in candidates:
        if candidate in module_index:
            return [module_index[candidate]]
    return []


def _resolve_go_import(raw_import: str, dir_files: Dict[str, List[str]]) -> List[str]:
    parts = raw_import.strip("/").split("/")
    for idx in range(len(parts)):
        suffix = "/".join(parts[idx:])
        if suffix in dir_files:
            return [f for f in dir_files[suffix] if f.endswith(".go")]
    return []


def _resolve_rust_import(
    src_rel: str, raw_import: str, module_index: Dict[str, str]
) -> List[str]:
    cleaned = raw_import.split("{", 1)[0].strip().rstrip(":")
    if cleaned.startswith("crate::"):
        parts = [p for p in cleaned[7:].split("::") if p and p != "*"]
        for end in range(len(parts), 0, -1):
            candidate = "src/" + "/".join(parts[:end])
            if candidate in module_index:
                return [module_index[candidate]]
    elif cleaned.startswith("super::"):
        parent = os.path.dirname(os.path.dirname(src_rel))
        part = cleaned[7:].split("::", 1)[0]
        candidate = ("%s/%s" % (parent, part)).lstrip("/")
        if candidate in module_index:
            return [module_index[candidate]]
    return []

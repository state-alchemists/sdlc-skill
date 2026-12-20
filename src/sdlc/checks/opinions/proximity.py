"""Directory organization & proximity gate: flat prefix clusters, import affinity, stutter, test mirror."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002, CLI:REQ-004

from __future__ import annotations

import collections
import os
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from sdlc.checks.finding import CheckReport, get_finding_severity
from sdlc.checks.shape.exempt import find_shape_exemption
from sdlc.checks.shape.fanout import BARREL_FILENAMES
from sdlc.checks.shape.report import emit, get_allow_fix
from sdlc.config.schema import EngineConfig, OrganizationOpinionConfig

GENERIC_PREFIXES = frozenset(
    {"test", "base", "abstract", "any", "index", "main", "init", "common", "shared"}
)
SOURCE_ROOT_NAMES = frozenset({"src", "lib", "pkg", "app", "internal"})


def check_organization_proximity(
    root: Path,
    engine_config: EngineConfig,
    all_scanned: List[Tuple[str, str]],
    import_graph: Dict[str, Set[str]],
    scope_files: Optional[Set[str]],
    report: CheckReport,
) -> None:
    """Enforce directory grouping, import proximity, no path stutter, and optional test mirror."""
    cfg = engine_config.opinions.organization
    if not cfg.enabled:
        return
    severity = get_finding_severity(cfg.severity)
    source_files = [
        rel
        for rel, role in all_scanned
        if role == "source" and os.path.basename(rel) not in BARREL_FILENAMES
    ]
    if cfg.detect_flat_prefix_clusters:
        _check_flat_prefix_clusters(source_files, cfg, scope_files, severity, report)
    if cfg.check_import_proximity and import_graph:
        _check_import_proximity(
            source_files, import_graph, cfg, scope_files, severity, report
        )
    if cfg.forbid_path_stutter:
        _check_path_stutter(source_files, cfg, scope_files, severity, report)
    if cfg.require_mirrored_tests:
        _check_mirrored_tests(all_scanned, cfg, scope_files, severity, report)


def _check_flat_prefix_clusters(
    source_files: List[str],
    cfg: OrganizationOpinionConfig,
    scope_files: Optional[Set[str]],
    severity: str,
    report: CheckReport,
) -> None:
    by_dir: Dict[str, List[str]] = collections.defaultdict(list)
    for rel in source_files:
        by_dir[os.path.dirname(rel) or "."].append(rel)
    for directory, files in sorted(by_dir.items()):
        if len(files) < cfg.min_cluster_size + 1:
            continue
        if scope_files is not None and not any(f in scope_files for f in files):
            continue
        if find_shape_exemption(directory, cfg.allow) is not None:
            continue
        clusters = _group_prefix_clusters(files, cfg.min_cluster_size)
        for prefix, members in sorted(clusters.items()):
            emit(
                report,
                severity,
                "flat-prefix-cluster",
                "Directory '%s' has %d flat '%s_*' files (%s); group related files into '%s/%s/'."
                % (
                    directory,
                    len(members),
                    prefix,
                    ", ".join(os.path.basename(m) for m in members[:4]),
                    directory,
                    prefix,
                ),
                directory,
                get_allow_fix(
                    "organization",
                    directory,
                    "move the '%s_*' files into %s/" % (prefix, prefix),
                ),
            )


def _group_prefix_clusters(files: List[str], min_size: int) -> Dict[str, List[str]]:
    buckets: Dict[str, List[str]] = collections.defaultdict(list)
    for rel in sorted(files):
        stem = os.path.splitext(os.path.basename(rel))[0].lower()
        sep = "_" if "_" in stem else ("-" if "-" in stem else "")
        if not sep:
            continue
        prefix = stem.split(sep, 1)[0]
        if len(prefix) >= 3 and prefix not in GENERIC_PREFIXES:
            buckets[prefix].append(rel)
    return {
        prefix: members
        for prefix, members in buckets.items()
        if len(members) >= min_size and len(members) < len(files)
    }


def _check_import_proximity(
    source_files: List[str],
    import_graph: Dict[str, Set[str]],
    cfg: OrganizationOpinionConfig,
    scope_files: Optional[Set[str]],
    severity: str,
    report: CheckReport,
) -> None:
    inbound: Dict[str, Set[str]] = collections.defaultdict(set)
    for src, targets in import_graph.items():
        for dst in targets:
            inbound[dst].add(src)
    for rel in sorted(source_files):
        if scope_files is not None and rel not in scope_files:
            continue
        if find_shape_exemption(rel, cfg.allow) is not None:
            continue
        own_dir = os.path.dirname(rel) or "."
        neighbors = set(import_graph.get(rel, ())) | inbound.get(rel, set())
        if len(neighbors) < 2:
            continue
        dir_counts = collections.Counter(os.path.dirname(n) or "." for n in neighbors)
        if dir_counts.get(own_dir, 0) > 0:
            continue
        best_dir, best_count = dir_counts.most_common(1)[0]
        if best_count >= 2 and len(dir_counts) == 1 and best_dir != own_dir:
            emit(
                report,
                severity,
                "import-proximity",
                "'%s' connects only to '%s/' (%d links, 0 in '%s/'); consider moving it closer to related code."
                % (rel, best_dir, best_count, own_dir),
                rel,
                get_allow_fix(
                    "organization", rel, "move %s into %s/" % (rel, best_dir)
                ),
            )


def _check_path_stutter(
    source_files: List[str],
    cfg: OrganizationOpinionConfig,
    scope_files: Optional[Set[str]],
    severity: str,
    report: CheckReport,
) -> None:
    for rel in sorted(source_files):
        if scope_files is not None and rel not in scope_files:
            continue
        if find_shape_exemption(rel, cfg.allow) is not None:
            continue
        parts = rel.split("/")
        if len(parts) < 3:
            continue
        stem = os.path.splitext(parts[-1])[0].lower()
        parent = parts[-2].lower()
        grandparent = parts[-3].lower()
        if stem == parent and grandparent not in SOURCE_ROOT_NAMES:
            emit(
                report,
                severity,
                "path-stutter",
                "Path '%s' repeats '%s' in both directory and filename; flatten to '%s/%s'."
                % (rel, parent, "/".join(parts[:-2]), parts[-1]),
                rel,
                get_allow_fix(
                    "organization",
                    rel,
                    "move %s up to %s/%s" % (rel, "/".join(parts[:-2]), parts[-1]),
                ),
            )


def _check_mirrored_tests(
    all_scanned: List[Tuple[str, str]],
    cfg: OrganizationOpinionConfig,
    scope_files: Optional[Set[str]],
    severity: str,
    report: CheckReport,
) -> None:
    src_dirs = _collect_relative_packages(all_scanned, "source")
    test_dirs = _collect_relative_packages(all_scanned, "test")
    if not src_dirs or not test_dirs:
        return
    for pkg_dir, sample_path in sorted(src_dirs.items()):
        if not pkg_dir or pkg_dir in test_dirs:
            continue
        if scope_files is not None and sample_path not in scope_files:
            continue
        if find_shape_exemption(sample_path, cfg.allow) is not None:
            continue
        emit(
            report,
            severity,
            "test-mirror",
            "Source package '%s' has no mirrored test directory; place its tests beside it."
            % pkg_dir,
            sample_path,
            get_allow_fix(
                "organization",
                sample_path,
                "create a test directory for '%s'" % pkg_dir,
            ),
        )


def _collect_relative_packages(
    all_scanned: List[Tuple[str, str]], target_role: str
) -> Dict[str, str]:
    packages: Dict[str, str] = {}
    for rel, role in all_scanned:
        if role != target_role or os.path.basename(rel) in BARREL_FILENAMES:
            continue
        parts = [p for p in rel.split("/")[:-1] if p]
        if not parts:
            continue
        if parts[0] in ("src", "tests", "test"):
            parts = parts[1:]
        if parts:
            key = "/".join(parts)
            packages.setdefault(key, rel)
    return packages

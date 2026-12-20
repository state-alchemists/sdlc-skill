"""Typed dataclasses for toggle-able code-craft opinions and ratchet policy."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002, CLI:REQ-003

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple


@dataclass(frozen=True)
class LinesOpinionConfig:
    enabled: bool = True
    severity: str = "warning"
    max_file_lines: Optional[int] = 300
    max_test_file_lines: Optional[int] = 500
    max_function_lines: Optional[int] = 50
    max_document_lines: Optional[int] = 250
    max_spec_lines: Optional[int] = 450
    max_line_length: Optional[int] = None
    exclude_module_docstring: bool = False
    forbid_line_citations_in_docs: bool = False
    allow: Dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class FileSizeOpinionConfig:
    enabled: bool = True
    severity: str = "warning"
    max_file_bytes: Optional[int] = None
    max_test_file_bytes: Optional[int] = None
    allow: Dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ComplexityOpinionConfig:
    enabled: bool = False
    severity: str = "warning"
    max_cyclomatic: Optional[int] = 12
    max_cognitive: Optional[int] = 15
    max_nesting_depth: Optional[int] = 3
    max_parameters: Optional[int] = 5
    forbid_bool_parameters: bool = False
    scope_nested_functions: bool = True
    allow: Dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class LayerRuleConfig:
    name: str
    paths: Tuple[str, ...] = ()
    depends_on: Tuple[str, ...] = ()


@dataclass(frozen=True)
class OrganizationOpinionConfig:
    enabled: bool = True
    severity: str = "warning"
    max_files_per_directory: Optional[int] = 10
    max_requirements_per_file: Optional[int] = 10
    max_requirements_per_spec: Optional[int] = 10
    detect_flat_prefix_clusters: bool = False
    min_cluster_size: int = 3
    check_import_proximity: bool = False
    forbid_path_stutter: bool = False
    require_mirrored_tests: bool = False
    enforce_layout_dependencies: bool = False
    check_import_cycles: bool = False
    layers: Tuple[LayerRuleConfig, ...] = ()
    allow: Dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class OrderOpinionConfig:
    enabled: bool = False
    severity: str = "warning"
    public_above_private: bool = True
    caller_above_callee: bool = False
    allow: Dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class CommentsOpinionConfig:
    enabled: bool = True
    severity: str = "warning"
    max_comment_ratio: Optional[float] = 0.25
    check_restating_comments: bool = True
    check_excuse_comments: bool = True
    allow: Dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class RatchetConfig:
    tight: bool = False

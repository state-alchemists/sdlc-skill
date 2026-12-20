"""Parsers for toggle-able `opinions.*` and `ratchet` config sections."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002, CLI:REQ-003

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from sdlc.config.schema.coerce import (
    is_option_enabled,
    parse_allow_map,
    parse_optional_int,
    parse_optional_ratio,
    parse_severity,
    parse_word_list,
)
from sdlc.config.schema.opinions_types import (
    CommentsOpinionConfig,
    ComplexityOpinionConfig,
    FileSizeOpinionConfig,
    LayerRuleConfig,
    LinesOpinionConfig,
    OrderOpinionConfig,
    OrganizationOpinionConfig,
    RatchetConfig,
)


def parse_lines_opinion(section: Any, errors: List[str]) -> LinesOpinionConfig:
    """Parse `opinions.lines` with deep defaults preserved for omitted keys."""
    d = LinesOpinionConfig()
    if section is None:
        return d
    if not isinstance(section, dict):
        errors.append("opinions.lines must be a JSON object.")
        return d
    p = "opinions.lines"
    return LinesOpinionConfig(
        enabled=is_option_enabled(section, p, "enabled", True, errors),
        severity=parse_severity(section, p, errors),
        max_file_lines=parse_optional_int(
            section, p, "max_file_lines", errors, d.max_file_lines
        ),
        max_test_file_lines=parse_optional_int(
            section, p, "max_test_file_lines", errors, d.max_test_file_lines
        ),
        max_function_lines=parse_optional_int(
            section, p, "max_function_lines", errors, d.max_function_lines
        ),
        max_document_lines=parse_optional_int(
            section, p, "max_document_lines", errors, d.max_document_lines
        ),
        max_spec_lines=parse_optional_int(
            section, p, "max_spec_lines", errors, d.max_spec_lines
        ),
        max_line_length=parse_optional_int(
            section, p, "max_line_length", errors, d.max_line_length
        ),
        exclude_module_docstring=is_option_enabled(
            section, p, "exclude_module_docstring", d.exclude_module_docstring, errors
        ),
        forbid_line_citations_in_docs=is_option_enabled(
            section,
            p,
            "forbid_line_citations_in_docs",
            d.forbid_line_citations_in_docs,
            errors,
        ),
        allow=parse_allow_map(section.get("allow", {}), p, errors),
    )


def parse_file_size_opinion(section: Any, errors: List[str]) -> FileSizeOpinionConfig:
    """Parse `opinions.file_size` byte caps."""
    d = FileSizeOpinionConfig()
    if section is None:
        return d
    if not isinstance(section, dict):
        errors.append("opinions.file_size must be a JSON object.")
        return d
    p = "opinions.file_size"
    return FileSizeOpinionConfig(
        enabled=is_option_enabled(section, p, "enabled", True, errors),
        severity=parse_severity(section, p, errors),
        max_file_bytes=parse_optional_int(
            section, p, "max_file_bytes", errors, d.max_file_bytes
        ),
        max_test_file_bytes=parse_optional_int(
            section, p, "max_test_file_bytes", errors, d.max_test_file_bytes
        ),
        allow=parse_allow_map(section.get("allow", {}), p, errors),
    )


def parse_complexity_opinion(
    section: Any, errors: List[str]
) -> ComplexityOpinionConfig:
    """Parse `opinions.complexity` thresholds."""
    d = ComplexityOpinionConfig()
    if section is None:
        return d
    if not isinstance(section, dict):
        errors.append("opinions.complexity must be a JSON object.")
        return d
    p = "opinions.complexity"
    return ComplexityOpinionConfig(
        enabled=is_option_enabled(section, p, "enabled", True, errors),
        severity=parse_severity(section, p, errors),
        max_cyclomatic=parse_optional_int(
            section, p, "max_cyclomatic", errors, d.max_cyclomatic
        ),
        max_cognitive=parse_optional_int(
            section, p, "max_cognitive", errors, d.max_cognitive
        ),
        max_nesting_depth=parse_optional_int(
            section, p, "max_nesting_depth", errors, d.max_nesting_depth
        ),
        max_parameters=parse_optional_int(
            section, p, "max_parameters", errors, d.max_parameters
        ),
        forbid_bool_parameters=is_option_enabled(
            section, p, "forbid_bool_parameters", d.forbid_bool_parameters, errors
        ),
        scope_nested_functions=is_option_enabled(
            section, p, "scope_nested_functions", d.scope_nested_functions, errors
        ),
        allow=parse_allow_map(section.get("allow", {}), p, errors),
    )


def parse_organization_opinion(
    section: Any, errors: List[str]
) -> OrganizationOpinionConfig:
    """Parse `opinions.organization` directory, proximity, and layering rules."""
    d = OrganizationOpinionConfig()
    if section is None:
        return d
    if not isinstance(section, dict):
        errors.append("opinions.organization must be a JSON object.")
        return d
    p = "opinions.organization"
    min_cluster = parse_optional_int(
        section, p, "min_cluster_size", errors, d.min_cluster_size
    )
    flag_names = (
        "detect_flat_prefix_clusters",
        "check_import_proximity",
        "forbid_path_stutter",
        "require_mirrored_tests",
        "enforce_layout_dependencies",
        "check_import_cycles",
    )
    flags = {
        name: is_option_enabled(section, p, name, getattr(d, name), errors)
        for name in flag_names
    }
    return OrganizationOpinionConfig(
        enabled=is_option_enabled(section, p, "enabled", True, errors),
        severity=parse_severity(section, p, errors),
        max_files_per_directory=parse_optional_int(
            section, p, "max_files_per_directory", errors, d.max_files_per_directory
        ),
        max_requirements_per_file=parse_optional_int(
            section, p, "max_requirements_per_file", errors, d.max_requirements_per_file
        ),
        max_requirements_per_spec=parse_optional_int(
            section, p, "max_requirements_per_spec", errors, d.max_requirements_per_spec
        ),
        min_cluster_size=d.min_cluster_size if min_cluster is None else min_cluster,
        layers=_parse_layer_rules(section.get("layers"), errors),
        allow=parse_allow_map(section.get("allow", {}), p, errors),
        **flags,
    )


def parse_order_opinion(section: Any, errors: List[str]) -> OrderOpinionConfig:
    """Parse `opinions.order` declaration-order rules."""
    d = OrderOpinionConfig()
    if section is None:
        return d
    if not isinstance(section, dict):
        errors.append("opinions.order must be a JSON object.")
        return d
    p = "opinions.order"
    return OrderOpinionConfig(
        enabled=is_option_enabled(section, p, "enabled", True, errors),
        severity=parse_severity(section, p, errors),
        public_above_private=is_option_enabled(
            section, p, "public_above_private", d.public_above_private, errors
        ),
        caller_above_callee=is_option_enabled(
            section, p, "caller_above_callee", d.caller_above_callee, errors
        ),
        allow=parse_allow_map(section.get("allow", {}), p, errors),
    )


def parse_comments_opinion(section: Any, errors: List[str]) -> CommentsOpinionConfig:
    """Parse `opinions.comments` density, restating, and excuse-comment rules."""
    d = CommentsOpinionConfig()
    if section is None:
        return d
    if not isinstance(section, dict):
        errors.append("opinions.comments must be a JSON object.")
        return d
    p = "opinions.comments"
    return CommentsOpinionConfig(
        enabled=is_option_enabled(section, p, "enabled", True, errors),
        severity=parse_severity(section, p, errors),
        max_comment_ratio=parse_optional_ratio(
            section, p, "max_comment_ratio", errors, d.max_comment_ratio
        ),
        check_restating_comments=is_option_enabled(
            section, p, "check_restating_comments", d.check_restating_comments, errors
        ),
        check_excuse_comments=is_option_enabled(
            section, p, "check_excuse_comments", d.check_excuse_comments, errors
        ),
        allow=parse_allow_map(section.get("allow", {}), p, errors),
    )


def parse_ratchet_section(section: Any, errors: List[str]) -> RatchetConfig:
    """Parse top-level `ratchet` section."""
    if section is None:
        return RatchetConfig()
    if not isinstance(section, dict):
        errors.append("ratchet must be a JSON object.")
        return RatchetConfig()
    return RatchetConfig(
        tight=is_option_enabled(section, "ratchet", "tight", False, errors)
    )


def _parse_layer_rules(
    raw_layers: Any, errors: List[str]
) -> Tuple[LayerRuleConfig, ...]:
    if raw_layers is None:
        return ()
    if not isinstance(raw_layers, list):
        errors.append("opinions.organization.layers must be a list of layer objects.")
        return ()
    parsed: List[LayerRuleConfig] = []
    for index, item in enumerate(raw_layers):
        prefix = "opinions.organization.layers[%d]" % index
        if not isinstance(item, dict):
            errors.append("%s must be a JSON object." % prefix)
            continue
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append("%s.name must be a non-empty string." % prefix)
            continue
        paths = parse_word_list(item, prefix, "paths", (), errors)
        depends_on = parse_word_list(item, prefix, "depends_on", (), errors)
        parsed.append(
            LayerRuleConfig(name=name.strip(), paths=paths, depends_on=depends_on)
        )
    return tuple(parsed)

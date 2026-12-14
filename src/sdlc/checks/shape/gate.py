"""The shape gate: run lines, file-size, directory fan-out, and spec/doc rules."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Tuple

from sdlc.artifacts.symbols import ParsedFileSymbols
from sdlc.checks.finding import CheckReport, ERROR, WARNING
from sdlc.checks.shape.documents import check_document_sizes
from sdlc.checks.shape.fanout import check_directory_fanout
from sdlc.checks.shape.size import (
    check_file_byte_sizes,
    check_file_sizes,
    check_function_sizes,
    check_requirements_per_file,
    check_spec_sizes,
)
from sdlc.checks.traceability import TraceabilityContext
from sdlc.config.schema import EngineConfig


def check_code_shape(
    root: Path,
    engine_config: EngineConfig,
    context: TraceabilityContext,
    scanned: List[Tuple[str, str]],
    symbols_by_path: Dict[str, ParsedFileSymbols],
    report: CheckReport,
    only_feature: Optional[str] = None,
    skip_documents: bool = False,
) -> None:
    """Run line, file-byte, function, doc, requirement-density, and dir fan-out checks."""
    opinions = engine_config.opinions
    lines_cfg = opinions.lines
    size_cfg = opinions.file_size
    org_cfg = opinions.organization
    if lines_cfg.enabled:
        lines_sev = ERROR if lines_cfg.severity == "error" else WARNING
        check_file_sizes(root, scanned, lines_cfg, lines_sev, report)
        check_function_sizes(symbols_by_path, lines_cfg, lines_sev, report)
        if only_feature is None and not skip_documents:
            check_document_sizes(
                root, engine_config.docs_root, lines_cfg, lines_sev, report
            )
    if size_cfg.enabled:
        size_sev = ERROR if size_cfg.severity == "error" else WARNING
        check_file_byte_sizes(root, scanned, size_cfg, size_sev, report)
    if org_cfg.enabled:
        org_sev = ERROR if org_cfg.severity == "error" else WARNING
        check_directory_fanout(scanned, org_cfg, org_sev, report)
        check_requirements_per_file(context.tags, org_cfg, org_sev, report)
        check_spec_sizes(context.specs_by_slug, org_cfg, org_sev, report, only_feature)

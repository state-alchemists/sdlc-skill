"""The shape gate: run every configured rule and report what it finds."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Tuple

from sdlc.artifacts.symbols import ParsedFileSymbols
from sdlc.checks.finding import CheckReport, ERROR
from sdlc.checks.shape.documents import check_document_sizes
from sdlc.checks.shape.fanout import check_directory_fanout
from sdlc.checks.shape.size import (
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
) -> None:
    """Run file/function/doc length, requirement-density, and dir fan-out checks."""
    shape = engine_config.shape
    if not shape.enabled:
        return
    severity = ERROR if shape.severity == "error" else "warning"
    check_file_sizes(root, scanned, shape, severity, report)
    check_function_sizes(symbols_by_path, shape, severity, report)
    check_directory_fanout(scanned, shape, severity, report)
    check_requirements_per_file(context.tags, shape, severity, report)
    check_spec_sizes(context.specs_by_slug, shape, severity, report, only_feature)
    if only_feature is None:
        check_document_sizes(root, engine_config.docs_root, shape, severity, report)

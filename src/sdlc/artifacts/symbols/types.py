"""Symbol records shared by every language parser, plus the extension sets that route files."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-003, AST:REQ-002

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Set, Tuple

PYTHON_EXTS = frozenset({".py"})
JAVASCRIPT_EXTS = frozenset({".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"})
GO_EXTS = frozenset({".go"})
RUST_EXTS = frozenset({".rs"})
JAVA_CS_EXTS = frozenset({".java", ".cs", ".kt"})


@dataclass(frozen=True)
class FunctionSymbol:
    name: str
    kind: str
    owner: str
    is_public: bool
    returns_bool: bool
    start_line: int
    end_line: int
    calls: Tuple[str, ...] = ()
    decorators: Tuple[str, ...] = ()
    param_count: int = 0
    bool_param_count: int = 0
    cyclomatic: int = 1
    cognitive: int = 0
    max_nesting: int = 0

    def get_line_count(self) -> int:
        return max(1, self.end_line - self.start_line + 1)


@dataclass(frozen=True)
class NameSymbol:
    name: str
    kind: str
    start_line: int


@dataclass(frozen=True)
class ParsedFileSymbols:
    language: str
    functions: List[FunctionSymbol] = field(default_factory=list)
    names: List[NameSymbol] = field(default_factory=list)
    imports: List[str] = field(default_factory=list)
    exported_names: Optional[Set[str]] = None
    parser_backend: str = "heuristic"

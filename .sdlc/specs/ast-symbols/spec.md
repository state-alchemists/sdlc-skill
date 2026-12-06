# Feature Spec: Optional Tree-sitter AST backend

**Feature Key:** AST

Optional `zrb-sdlc-skill[ast]` Tree-sitter backend behind `src/sdlc/artifacts/symbols/` for accurate multi-language symbol, signature, import, and call extraction, while keeping the core package stdlib-only on Python 3.8+ (RULE-001).

## Requirements

- `REQ-001` (AC-014): The package metadata SHALL declare an optional `ast` extra (`tree-sitter` and `tree-sitter-language-pack`) while keeping required core dependencies empty.
- `REQ-002` (AC-014): WHEN a non-Python source file is parsed, the symbol dispatcher SHALL use Tree-sitter when installed and fall back to the built-in parser without raising an error when unavailable.
- `REQ-003` (AC-014): WHEN Tree-sitter parses a JS/TS, Go, Rust, or Java/C#/Kotlin syntax tree, the extractor SHALL collect functions and methods with exact line spans, enclosing owner, visibility, boolean return type, intra-file calls, named declarations, and imports.
- `REQ-004` (AC-014): WHEN whole-project `sdlc check` scans non-Python source files with symbol checks enabled and falls back to regex heuristics, the engine SHALL emit one `ast-backend` INFO finding naming the optional `zrb-sdlc-skill[ast]` install line.

## Non-Functional Requirements

| ID | Requirement | Target | Validated By |
|----|-------------|--------|--------------|
| NFR-001 | Core engine imports zero third-party packages when `[ast]` is uninstalled | dynamic import guarded by `ImportError` on Python 3.8+ | unit tests |

## Code Layout

| Path | Owns | Depends on |
|------|------|------------|
| `src/sdlc/artifacts/symbols/types.py` | Shared symbol dataclasses, extension sets, and backend tag | stdlib |
| `src/sdlc/artifacts/symbols/treesitter/` | Lazy Tree-sitter loader and CST/AST symbol extractor | `artifacts/symbols/types.py` |
| `src/sdlc/artifacts/symbols/dispatch.py` | Extension routing preferring Tree-sitter with heuristic fallback | `artifacts/symbols/types.py`, `artifacts/symbols/treesitter/` |
| `src/sdlc/config/tooling.py` | Advice sentence recommending optional `zrb-sdlc-skill[ast]` | stdlib |
| `src/sdlc/checks/runner.py` | Emits one `ast-backend` INFO advice when non-Python files use heuristic parsing | `artifacts/symbols/`, `config/tooling.py` |

## API Surface

| Method | Path | Request | Response | Auth |
|--------|------|---------|----------|------|
| Function | `sdlc.artifacts.symbols.dispatch.parse_file_symbols` | `Path`, optional `parser_loader` | `ParsedFileSymbols` with `parser_backend` (`ast`, `treesitter`, `heuristic`, `other`) | none |
| Function | `sdlc.artifacts.symbols.treesitter.parse_treesitter_symbols` | `Path`, source text, optional `parser_loader` | `ParsedFileSymbols` or `None` when unavailable | none |

## Error Handling

| Condition | Status | Body |
|-----------|--------|------|
| `tree-sitter` not installed | silent fallback | returns `None` from Tree-sitter loader; dispatcher uses built-in parser |
| Tree-sitter parser raises on malformed input | silent fallback | dispatcher falls back to built-in parser |

## Correctness

- **Zero hard dependencies:** importing `sdlc` without `tree-sitter` installed never raises `ImportError` or `ModuleNotFoundError`.
- **Fallback parity:** disabling or omitting Tree-sitter preserves existing heuristic parser behavior.
- **Line accuracy:** Tree-sitter extraction uses syntax node `start_point` / `end_point` rather than single-line regexes or brace counting.

## Entities

None — symbol records and backend labels are internal analysis structures.

## Test Plan

*Test naming convention: `case_<behaviour_stated_as_a_sentence>` using `tests/harness.py`.*

### Unit Tests
| ID | Req | Test Name | Input | Expected |
|----|-----|-----------|-------|----------|
| UT-001 | REQ-001, NFR-001 | `case_pyproject_declares_optional_ast_extra_without_core_deps` | `pyproject.toml` and stdlib-only import check | `dependencies = []` and `[project.optional-dependencies]` defines `ast` with `tree-sitter` |
| UT-002 | REQ-002 | `case_dispatch_prefers_treesitter_and_falls_back_when_absent` | TypeScript file with injected Tree-sitter loader vs unavailable loader | uses `treesitter` backend when available and falls back to `heuristic` cleanly when absent |
| UT-003 | REQ-003 | `case_treesitter_extractor_handles_multiline_ts_go_rust_and_java_nodes` | synthetic Tree-sitter CST nodes for multi-line TS, Go, Rust, and Java/C#/Kotlin | extracts functions, exact line spans, visibility, bool returns, owners, calls, names, and imports |
| UT-004 | REQ-004 | `case_check_emits_ast_backend_info_only_when_heuristics_run` | project with `.ts` file without Tree-sitter vs Python-only project | one `ast-backend` INFO naming `zrb-sdlc-skill[ast]` for `.ts`; none for Python-only |
| UT-005 | REQ-002 | `case_a_csharp_file_uses_the_language_pack_grammar_name` | `.cs` extension; `csharp` and `c_sharp` provider spellings | `.cs` maps to `csharp`, both spellings are tried, other grammars keep one name |
| UT-006 | REQ-002 | `case_a_provider_that_raises_is_treated_as_unavailable` | provider raising `DownloadError` for a grammar it lacks | loader returns `None`, dispatcher falls back to heuristics, nothing escapes |
| UT-007 | REQ-003 | `case_a_bool_return_is_read_when_the_grammar_names_no_field` | C#/Kotlin nodes with no return-type field, one `bool` and one `boolean` parameter | `bool` return read from the type child; a `boolean` parameter is not a bool return |

### Integration Tests
N/A — Tree-sitter wheels are optional and not installed in the stdlib-only CI job.

### End-to-End Tests
N/A — covered by synthetic node tests and optional live smoke testing when installed.

### Property-Based Tests
N/A — no property-testing framework configured.

### Design Property Coverage
| Property | Covered By | Notes |
|----------|------------|-------|
| Zero hard dependencies | UT-001, UT-002 | verified without `tree-sitter` installed |
| Fallback parity | UT-002 | dispatcher falls back to built-in parser on `None` or error |
| Line accuracy | UT-003 | multi-line signatures keep exact node line spans |

### Test Data Strategy
- **Fixtures**: synthetic Tree-sitter node trees matching `tree-sitter`'s `Node` protocol (`type`, `children`, `start_point`, `end_point`, `start_byte`, `end_byte`, `child_by_field_name`).
- **Cleanup**: `tempfile.TemporaryDirectory()` per case.

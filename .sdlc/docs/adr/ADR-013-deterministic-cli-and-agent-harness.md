# ADR-013: Deterministic standalone CLI engine and pluggable agent harness

## Status
Accepted (extends [ADR-001](ADR-001-chat-skills-not-a-cli.md) and [ADR-003](ADR-003-one-stdlib-validator-file.md))

## Context
Markdown-only skills cannot deterministically enforce approval boundaries, `.sdlc/` immutability during implementation, fresh-session review independence, retry caps, or code-shape gates (file/doc length, directory fan-out, declared `Code Layout`, and public-above-private ordering). Users invoke SDLC both interactively from AI coding tools (`zrb chat`, `agy`, `claude`, `codex`) and directly from a terminal, so a single framework-agnostic CLI removes the need for any `zrb`-specific plugin dependency.

## Decision
Adopt a modular standalone CLI architecture with thin skills on top:
1. **Modular stdlib Python engine (`src/sdlc/`)** — zero third-party or framework dependencies across the entire package (Python 3.8+, RULE-001), organized hierarchically with every module obeying the six code-shape rules. It owns the traceability engine itself (`sdlc/traceability/`, ADR-014), so there is no external file to delegate to or keep in sync.
2. **Pluggable `AnyAgentRunner` (`src/sdlc/agents/`) + deterministic workflows (`src/sdlc/workflow/`)** — `SubprocessAgentRunner` invokes headless coding agents (`zrb chat --interactive false`, `claude -p`, `codex exec`, or `agy`) with a `git diff -- .sdlc/` auto-revert guard, `SDLC_DEPTH` recursion limit, fresh isolated sessions for review, and Python-computed verdicts (RULE-006).
3. **Thin `SKILL.md` routers** — skills invoke `sdlc <cmd>` for deterministic steps while keeping human interviews and semantic judgement in chat. Brownfield shape adoption uses `.sdlc/ratchet.json` so violation counts may only decrease.

## Consequences
### Positive
- Zero framework dependency (`zrb`, `agy`, `claude`, `codex`, humans, and CI all call the exact same `sdlc` CLI).
- Deterministic `.sdlc/` protection, retry caps, fresh-session review, and shape/AST gates run in code.
- The engine is a package rather than one file; ADR-014 records how it is installed and why nothing is copied into a project.

### Negative
- Two surfaces (CLI + skills) must stay aligned via static prompt tests.
- Declaration order and naming are checked by the engine's own parsers for Python, Go, JS/TS, Rust and Java/C#/Kotlin. Anything type-aware or cross-module still needs the stack's linter wired through `commands` (`@typescript-eslint/member-ordering`, `golangci-lint`), and a project that wires none is told which one it is missing.

## Implements Rules
- RULE-001 — Standard library only
- RULE-004 — Everything exists once
- RULE-006 — No model in the gate
- RULE-007 — Naming (S-I-D + A/HC/LC)
- RULE-008 — The repository passes its own gate

## Verification
- `tests/test_sdlc_checks.py`, `tests/test_sdlc_cli.py`, `tests/test_sdlc_workflow.py` in `bin/test.sh`.
- `python3 -m sdlc check --strict` dogfooded over `src/sdlc/` in `bin/test.sh`.

## References
- [ADR-001](ADR-001-chat-skills-not-a-cli.md) · [ADR-003](ADR-003-one-stdlib-validator-file.md) · [ADR-008](ADR-008-rule-mapped-verdicts-and-review-independence.md) · [ADR-011](ADR-011-single-delegation-that-cannot-edit-the-spec.md)

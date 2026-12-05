---
name: sdlc-init
description: Set up a project for spec-driven development. Runs `sdlc init` for scaffolding, then interviews or drafts steering documents and `.sdlc/rules.md`.
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-init

Read `.sdlc/CONVENTIONS.md` (or `assets/CONVENTIONS.md` on a first run). Fill every document from `.sdlc/templates/<name>.md`; obtain dates from `date +%Y-%m-%d`.

## Phase 1: Discover & Branch

List the repo root, source directories, README, and manifests (`pyproject.toml`, `package.json`, `go.mod`, `Cargo.toml`, `pom.xml`). Apply `assets/CONVENTIONS.md` § Legacy layout (by content, never by directory name):

- **Legacy layout confirmed** → run Phase 2 only (never write steering docs beside legacy ones — they would form a parallel tree), name the triggering markers, and hand off to `/sdlc-adopt` (which completes setup).
- **Artifacts already under `.sdlc/`** → brownfield path (fill missing docs / `.sdlc/rules.md`; do not route to `/sdlc-adopt`).
- **Greenfield** (no source/README) → Phase 3a. **Brownfield** → Phase 3b.

## Phase 2: Scaffolding (`sdlc init`)

Run `sdlc init --dry-run` (or inspect `assets/`) and install on one Tier-2 affirmative. Upgrade rules:

| File | On re-run |
|---|---|
| `templates/*.md` | **Never overwrite.** Install only missing templates. |
| `config.json` | **Never overwrite.** Records project layout and shape limits. |
| `tools/sdlc-validate.py` | **Always refresh.** |
| `CONVENTIONS.md`, `ANNOTATION.md` | Refresh only after showing a diff (Tier-1 if modified). |

On the legacy branch, stop after Phase 2 with an action block (CONVENTIONS.md § Session handoff):

```
Next, in a fresh session:

  [ ] /sdlc-adopt      relocates <legacy paths> under .sdlc/ and finishes setup
```

## Phase 3–4: Steering Documents (Tier-2 batch)

- **3a Greenfield:** interview one question at a time for `product.md` (problem, users, success, scope/out-of-scope, alternatives, stakeholders), `tech.md` (stack, constraints), and `test-strategy.md` (levels, naming, CI gates, environments).
- **3b Brownfield:** derive `tech.md` and `test-strategy.md` from manifests/CI, draft `product.md` from README, interview gaps, and present the full draft for approval.
- Write `AGENTS.md` at repo root and `{product,tech,test-strategy}.md` under `layout.docs_root` (default `.sdlc/docs/`, or `_docs` if map pages already live there).

## Phase 5: Constitution (`.sdlc/rules.md`)

Elicit `RULE-001`–`RULE-998` (categories: `Forbidden Patterns`, `Required Patterns`, `Compliance & Security`, `Quality Gates`, `Coding Standards`; `RULE-999` is `Process` Override sentinel).

- For every banned pattern, record the **paved-road replacement** and enforcing linter/checker (`.sdlc/CONVENTIONS.md` § Enforcement hierarchy).
- Ask which project linters cap function length, enforce naming/declaration order (`.sdlc/CONVENTIONS.md` § Code shape), and block cross-layer imports; wire commands into `test-strategy.md` and `.sdlc/config.json` → `commands`.
- Before writing a review-only rule, ask once if an API constraint, linter, or checker can enforce it instead. Modifying an existing rule is Tier-1.

## Phase 6: Verify & Handoff

Run `sdlc check` (fallback: `python3 .sdlc/tools/sdlc-validate.py`). Confirm layout overrides in `.sdlc/config.json` (never assume a fixed layout), recommend adding `sdlc check --strict` to CI, then end with a Session handoff action block:

```
Next, in a fresh session:

  [ ] /sdlc-plan       elicit the problem brief, entities, ADRs and architecture
```
